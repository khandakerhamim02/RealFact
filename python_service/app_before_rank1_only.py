import os
import re
import sqlite3
import unicodedata
from pathlib import Path
from contextlib import contextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import numpy as np

load_dotenv()

DB_PATH = os.getenv("WIKIPEDIA_BM25_DB", r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db")
MODEL_NAME = os.getenv("NLI_MODEL_NAME", "cross-encoder/nli-MiniLM2-L6-H768")
DEVICE = os.getenv("NLI_DEVICE", "cpu")

app = FastAPI(title="TruthGard Python Evidence Service")
_model = None

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "being", "in", "on", "at", "to", "of", "for", "from", "by",
    "with", "and", "or", "but", "as", "it", "its", "this", "that",
    "these", "those", "do", "does", "did", "has", "have", "had",
    "can", "could", "will", "would", "should", "located"
}


class AnalyzeRequest(BaseModel):
    claim: str = Field(min_length=8, max_length=1200)
    top_k: int = Field(default=5, ge=1, le=5)


def raw_tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"[^\W_]+", text, flags=re.UNICODE)


def tokens(text):
    return list(dict.fromkeys(
        t for t in raw_tokens(text)
        if len(t) > 1 and t not in STOPWORDS
    ))[:30]


def fts_query(claim):
    terms = tokens(claim)
    return " OR ".join('"' + t + '"' for t in terms)


def extract_subject(claim):
    text = claim.strip().rstrip(".?!")

    match = re.search(
        r"\b(?:is|are|was|were|has|have|does|do)\b",
        text,
        flags=re.IGNORECASE
    )

    if match:
        text = text[:match.start()]

    text = re.sub(
        r"^(the|a|an)\s+",
        "",
        text.strip(),
        flags=re.IGNORECASE
    )

    return text.strip().lower()


def title_phrases(claim):
    subject = extract_subject(claim)
    return [subject] if len(tokens(subject)) >= 2 else []


@contextmanager
def connect():
    if not Path(DB_PATH).exists():
        raise FileNotFoundError(f"BM25 database not found: {DB_PATH}")

    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row

    try:
        yield con
    finally:
        con.close()


def retrieve(claim, top_k):
    query = fts_query(claim)
    phrases = title_phrases(claim)
    claim_terms = set(tokens(claim))
    candidates = {}

    with connect() as con:
        # Sentence-level BM25 retrieval
        if query:
            rows = con.execute("""
                SELECT page_title, page_id, sentence_id, sentence,
                       bm25(evidence, 5.0, 1.0) AS score
                FROM evidence
                WHERE evidence MATCH ?
                ORDER BY score
                LIMIT 40
            """, (query,)).fetchall()

            for rank, row in enumerate(rows, start=1):
                key = (row["page_id"], row["sentence_id"])
                candidates[key] = {
                    "page_title": row["page_title"],
                    "page_id": row["page_id"],
                    "sentence_id": row["sentence_id"],
                    "evidence": row["sentence"],
                    "bm25_score": float(row["score"]),
                    "bm25_rank": rank,
                    "retrieval_source": "sentence_bm25"
                }

        # Limited title phrase searches using the existing FTS index
        for phrase in phrases:
            phrase_query = '"' + phrase.replace('"', '""') + '"'

            title_rows = con.execute("""
                SELECT DISTINCT page_title
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 10
            """, (phrase_query,)).fetchall()

            if not title_rows:
                continue

            sentence_rows = con.execute("""
                SELECT page_title, page_id, sentence_id, sentence,
                       bm25(evidence, 5.0, 1.0) AS score
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 30
            """, (phrase_query,)).fetchall()

            for row in sentence_rows:
                normalized_title = " ".join(raw_tokens(row["page_title"]))

                if normalized_title != phrase:
                    continue

                key = (row["page_id"], row["sentence_id"])

                if key not in candidates:
                    candidates[key] = {
                        "page_title": row["page_title"],
                        "page_id": row["page_id"],
                        "sentence_id": row["sentence_id"],
                        "evidence": row["sentence"],
                        "bm25_score": float(row["score"]),
                        "bm25_rank": None,
                        "retrieval_source": "title_match"
                    }
                else:
                    candidates[key]["retrieval_source"] = "sentence_bm25+title_match"

    ranked = []

    for item in candidates.values():
        title = " ".join(raw_tokens(item["page_title"]))
        sentence_terms = set(tokens(item["evidence"]))

        title_score = 0.0
        for phrase in phrases:
            if title == phrase:
                title_score = max(title_score, 100.0)

        overlap = (
            len(sentence_terms.intersection(claim_terms)) / len(claim_terms)
            if claim_terms else 0.0
        )

        rank_bonus = (
            max(0.0, 10.0 - item["bm25_rank"])
            if item["bm25_rank"] is not None else 0.0
        )

        score = title_score * 2.0 + overlap * 20.0 + rank_bonus

        ranked.append({
            **item,
            "title_match_score": round(title_score, 4),
            "sentence_overlap": round(overlap, 4),
            "retrieval_score": round(score, 4)
        })

    ranked.sort(
        key=lambda x: (
            x["retrieval_score"],
            x["sentence_overlap"]
        ),
        reverse=True
    )

    results = []

    for rank, item in enumerate(ranked[:top_k], start=1):
        results.append({
            "rank": rank,
            "page_title": item["page_title"],
            "page_id": item["page_id"],
            "sentence_id": item["sentence_id"],
            "bm25_score": item["bm25_score"],
            "retrieval_score": item["retrieval_score"],
            "title_match_score": item["title_match_score"],
            "sentence_overlap": item["sentence_overlap"],
            "retrieval_source": item["retrieval_source"],
            "evidence": item["evidence"]
        })

    return results


def model():
    global _model

    if _model is None:
        from sentence_transformers import CrossEncoder
        _model = CrossEncoder(MODEL_NAME, device=DEVICE)

    return _model


def nli(claim, evidence):
    logits = np.asarray(
        model().predict(
            [(x["evidence"], claim) for x in evidence],
            batch_size=8,
            show_progress_bar=False
        )
    )

    if logits.ndim != 2 or logits.shape[1] != 3:
        raise RuntimeError(f"Unexpected NLI output shape: {logits.shape}")

    shifted = logits - np.max(logits, axis=1, keepdims=True)
    ex = np.exp(shifted)
    probs = ex / np.sum(ex, axis=1, keepdims=True)

    labels = ["REFUTES", "SUPPORTS", "NOT ENOUGH INFO"]
    rows = []

    for item, p in zip(evidence, probs):
        rows.append({
            **item,
            "nli_predicted_label": labels[int(np.argmax(p))],
            "nli_probabilities": {
                "REFUTES": float(p[0]),
                "SUPPORTS": float(p[1]),
                "NOT ENOUGH INFO": float(p[2])
            }
        })

    rank1_probs = probs[0]
    rank1_label = labels[int(np.argmax(rank1_probs))]

    final_probs = rank1_probs.copy()
    final_label = rank1_label
    used_ranks = [1]
    aggregation = "rank1_only"

    if rank1_label == "NOT ENOUGH INFO":
        decisive = []

        for index, p in enumerate(probs):
            label_index = int(np.argmax(p))
            label = labels[label_index]
            confidence = float(p[label_index])

            if label != "NOT ENOUGH INFO" and confidence >= 0.85:
                decisive.append((index, label, confidence))

        refutes = [x for x in decisive if x[1] == "REFUTES"]
        supports = [x for x in decisive if x[1] == "SUPPORTS"]

        if len(refutes) >= 2 and len(supports) == 0:
            selected = refutes
        elif len(supports) >= 2 and len(refutes) == 0:
            selected = supports
        else:
            selected = []

        if selected:
            indices = [x[0] for x in selected]
            final_probs = np.mean(probs[indices], axis=0)
            final_label = selected[0][1]
            used_ranks = [i + 1 for i in indices]
            aggregation = "topk_consensus_fallback"

    return {
        "aggregation": aggregation,
        "predictedLabel": final_label,
        "probabilities": {
            "REFUTES": float(final_probs[0]),
            "SUPPORTS": float(final_probs[1]),
            "NOT ENOUGH INFO": float(final_probs[2])
        },
        "used_evidence_ranks": used_ranks,
        "note": "Experimental Top-K consensus fallback; thresholds and aggregation require independent validation."
    }, rows


@app.get("/health")
def health():
    exists = Path(DB_PATH).exists()

    return {
        "status": "ok" if exists else "needs_configuration",
        "databaseConfigured": exists,
        "databasePath": DB_PATH,
        "modelLoaded": _model is not None
    }


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    try:
        evidence = retrieve(req.claim, req.top_k)

        if not evidence:
            return {
                "evidence": [],
                "ml": None,
                "message": "No evidence retrieved"
            }

        ml, evidence = nli(req.claim, evidence)

        return {
            "evidence": evidence,
            "ml": ml
        }

    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))
