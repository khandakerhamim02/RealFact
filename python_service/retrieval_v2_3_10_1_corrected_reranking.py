import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
V1_FILE = Path("fever_rank1_evaluation_300.jsonl")
GOLD_FILE = Path("retrieval_v2_3_2_exact_page_id_audit.json")
MISSED_FILE = Path("retrieval_v2_3_missed_claims.json")
OUTPUT_FILE = Path("retrieval_v2_3_10_1_corrected_reranking.json")

QUERY_LIMIT = 1000

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "being", "in", "on", "at", "to", "of", "for", "from", "by",
    "with", "and", "or", "but", "as", "it", "its", "this", "that",
    "these", "those", "do", "does", "did", "has", "have", "had",
    "can", "could", "will", "would", "should", "located"
}

def tokens(text):
    text = unicodedata.normalize("NFC", str(text).lower())
    raw = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return list(dict.fromkeys(
        t for t in raw if len(t) > 1 and t not in STOPWORDS
    ))[:30]

def load_jsonl(path):
    records = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                records[str(item["id"])] = item
    return records

def load_json_records(path, key):
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data[key]

def gold_pairs(record):
    pairs = set()
    for match in record.get("matches", []):
        page_id = str(match["page_id"])
        for check in match.get("sentence_checks", []):
            if check.get("found"):
                pairs.add((page_id, str(check["sentence_id"])))
    return pairs

def score_candidate(row, phrase, claim_terms):
    title_terms = set(tokens(row["page_title"]))
    phrase_terms = set(tokens(phrase))
    sentence_terms = set(tokens(row["sentence"]))

    title_coverage = (
        len(phrase_terms & title_terms) / len(phrase_terms)
        if phrase_terms else 0.0
    )

    claim_overlap = (
        len(set(claim_terms) & sentence_terms) / len(set(claim_terms))
        if claim_terms else 0.0
    )

    score = 100.0 * title_coverage + 20.0 * claim_overlap

    return {
        "title_coverage": round(title_coverage, 4),
        "claim_overlap": round(claim_overlap, 4),
        "unified_score": round(score, 4)
    }

def main():
    v1 = load_jsonl(V1_FILE)
    gold_records = load_json_records(GOLD_FILE, "results")
    missed = load_json_records(MISSED_FILE, "claims")

    gold_by_id = {
        str(x["claim_id"]): x for x in gold_records
    }

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row
    results = []

    try:
        for item in missed:
            cid = str(item["id"])

            if cid not in v1 or cid not in gold_by_id:
                print("SKIPPED:", cid)
                continue

            claim = item["claim"]
            claim_terms = tokens(claim)

            v1_evidence = (
                v1[cid].get("api_response", {}).get("evidence", [])[:5]
            )

            protected = []
            protected_keys = set()

            for ev in v1_evidence:
                key = (
                    str(ev.get("page_id", "")),
                    str(ev.get("sentence_id", ""))
                )
                if key not in protected_keys:
                    protected.append(ev)
                    protected_keys.add(key)

            additions = {}

            for candidate in item.get("candidates", []):
                phrase = candidate.get("text", "").strip()
                phrase_terms = tokens(phrase)

                context_terms = [
                    t for t in claim_terms
                    if t not in set(phrase_terms)
                ]

                if not phrase_terms or not context_terms:
                    continue

                title_query = (
                    'page_title : "' + phrase.replace('"', '""') + '"'
                )

                context_query = " OR ".join(
                    '"' + t.replace('"', '""') + '"'
                    for t in context_terms
                )

                try:
                    rows = con.execute("""
                        SELECT page_title, page_id, sentence_id, sentence,
                               bm25(evidence, 5.0, 1.0) AS bm25_score
                        FROM evidence
                        WHERE page_title MATCH ?
                           OR evidence MATCH ?
                        ORDER BY bm25_score ASC
                        LIMIT ?
                    """, (title_query, context_query, QUERY_LIMIT)).fetchall()

                except sqlite3.OperationalError as exc:
                    print("QUERY ERROR:", cid, phrase, str(exc))
                    continue

                for row in rows:
                    key = (
                        str(row["page_id"]),
                        str(row["sentence_id"])
                    )

                    if key in protected_keys:
                        continue

                    metrics = score_candidate(row, phrase, claim_terms)

                    candidate_data = {
                        "page_title": row["page_title"],
                        "page_id": key[0],
                        "sentence_id": key[1],
                        "evidence": row["sentence"],
                        "candidate_source": phrase,
                        "bm25_score": float(row["bm25_score"]),
                        **metrics
                    }

                    old = additions.get(key)

                    if (
                        old is None
                        or candidate_data["unified_score"] > old["unified_score"]
                    ):
                        additions[key] = candidate_data

            ranked = sorted(
                additions.values(),
                key=lambda x: (
                    -x["unified_score"],
                    -x["title_coverage"],
                    -x["claim_overlap"],
                    x["bm25_score"]
                )
            )

            combined = protected + ranked
            gold = gold_pairs(gold_by_id[cid])

            def hit(k):
                return any(
                    (
                        str(ev.get("page_id", "")),
                        str(ev.get("sentence_id", ""))
                    ) in gold
                    for ev in combined[:k]
                )

            result = {
                "id": item["id"],
                "claim": claim,
                "v1_top5": protected,
                "v1_top5_preserved": True,
                "unique_additions": len(ranked),
                "hit_at_5": hit(5),
                "hit_at_10": hit(10),
                "hit_at_20": hit(20),
                "hit_at_50": hit(50),
                "top50": combined[:50]
            }

            results.append(result)

            print(
                "ID:", cid,
                "| Top5:", hit(5),
                "| Top10:", hit(10),
                "| Top20:", hit(20),
                "| Top50:", hit(50),
                "| Additions:", len(ranked)
            )

    finally:
        con.close()

    total = len(results)

    summary = {
        "method": "BM25 candidate retrieval + unified title and claim overlap reranking",
        "claims": total,
        "query_limit": QUERY_LIMIT,
        "v1_top5_preserved_all": all(
            x["v1_top5_preserved"] for x in results
        ),
        "hit_at_5": sum(x["hit_at_5"] for x in results),
        "hit_at_10": sum(x["hit_at_10"] for x in results),
        "hit_at_20": sum(x["hit_at_20"] for x in results),
        "hit_at_50": sum(x["hit_at_50"] for x in results),
        "average_unique_additions": (
            round(sum(x["unique_additions"] for x in results) / total, 2)
            if total else 0
        )
    }

    OUTPUT_FILE.write_text(
        json.dumps({
            "summary": summary,
            "claims": results
        }, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.10.1 CORRECTED RERANKING ==========")
    print(json.dumps(summary, indent=2))
    print("\nSaved:", OUTPUT_FILE)

if __name__ == "__main__":
    main()
