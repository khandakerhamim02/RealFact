import json
import re
import sqlite3
import numpy as np
from sentence_transformers import CrossEncoder

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"
MODEL_NAME = "cross-encoder/nli-MiniLM2-L6-H768"

TARGETS = {"85895", "124215"}

IGNORE = {
    "american", "russian", "japanese", "february", "june",
    "five", "first", "second", "third"
}
BRIDGES = {"by", "the", "of", "and", "de", "van", "von", "to", "a", "an"}

def normalize(text):
    text = text.lower().replace("-lrb-", " ").replace("-rrb-", " ")
    return re.findall(r"[a-z0-9]+", text)

def extract_entities(claim):
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    entities, current = [], []

    for word in words:
        low = word.lower()
        if low in {"the", "a", "an"} and not current:
            continue
        if low in IGNORE:
            if current:
                entities.append(" ".join(current))
                current = []
            continue
        if word[0].isupper():
            current.append(word)
        elif low in BRIDGES and current:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    result = []
    for entity in entities:
        if entity and entity.lower() not in [x.lower() for x in result]:
            result.append(entity)

    return [
        e for e in result
        if not any(
            e.lower() != other.lower()
            and re.search(
                r"(?<![A-Za-z0-9])" + re.escape(e) +
                r"(?![A-Za-z0-9])", other, re.I
            )
            for other in result
        )
    ]

def strict_match(title, entity):
    a, b = normalize(title), normalize(entity)
    while a and a[0] in {"the", "a", "an"}:
        a.pop(0)
    while b and b[0] in {"the", "a", "an"}:
        b.pop(0)
    return bool(b) and a[:len(b)] == b

with open(SOURCE, encoding="utf-8") as f:
    source = {
        str(x["id"]): x
        for x in (json.loads(line) for line in f if line.strip())
    }

conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.row_factory = sqlite3.Row

model = CrossEncoder(MODEL_NAME, device="cpu")
labels = ["REFUTES", "SUPPORTS", "NOT ENOUGH INFO"]

for cid in sorted(TARGETS):
    item = source[cid]
    claim = item["claim"]
    gold_label = item["gold_label"]

    gold = {
        (str(ev[2]), str(ev[3]))
        for group in item.get("gold_evidence", [])
        for ev in group
        if len(ev) >= 4
    }

    pages = {}
    for entity in extract_entities(claim):
        query = '"' + entity.replace('"', '""') + '"'

        cur.execute("""
            SELECT DISTINCT page_title, page_id
            FROM evidence
            WHERE page_title MATCH ?
            LIMIT 5000
        """, (query,))

        for row in cur.fetchall():
            if strict_match(row["page_title"], entity):
                pages[str(row["page_id"])] = (
                    row["page_title"], query
                )

    claim_terms = set(normalize(claim))
    ranked_pages = sorted(
        pages.items(),
        key=lambda p: (
            len(claim_terms & set(normalize(p[1][0]))),
            -len(normalize(p[1][0]))
        ),
        reverse=True
    )[:30]

    evidence = {}
    for pid, (title, query) in ranked_pages:
        cur.execute("""
            SELECT page_title, page_id, sentence_id, sentence
            FROM evidence
            WHERE page_title MATCH ? AND page_id = ?
            LIMIT 1000
        """, (query, pid))

        for row in cur.fetchall():
            key = (str(row["page_id"]), str(row["sentence_id"]))
            evidence[key] = {
                "title": row["page_title"],
                "sentence": row["sentence"]
            }

    items = list(evidence.items())
    pairs = [(row["sentence"], claim) for _, row in items]

    logits = np.asarray(
        model.predict(pairs, batch_size=8, show_progress_bar=False)
    )
    logits = logits - np.max(logits, axis=1, keepdims=True)
    probs = np.exp(logits)
    probs = probs / probs.sum(axis=1, keepdims=True)

    ranked = []
    for (key, row), p in zip(items, probs):
        score = float(p[0] + p[1])
        ranked.append((score, key, row, p))

    ranked.sort(key=lambda x: x[0], reverse=True)

    print("\n" + "=" * 75)
    print("ID:", cid)
    print("Claim:", claim)
    print("Gold label:", gold_label)
    print("Candidate sentences:", len(items))
    print("Gold sentence count:", len(gold))

    gold_ranks = [
        rank for rank, (_, key, _, _) in enumerate(ranked, 1)
        if key in gold
    ]
    print("Gold sentence ranks:", gold_ranks)

    print("\nTOP 10 BY NLI DECISIVENESS:")
    for rank, (score, key, row, p) in enumerate(ranked[:10], 1):
        marker = " **GOLD**" if key in gold else ""
        print(
            f"{rank}. decisive={score:.4f} | "
            f"REFUTES={p[0]:.3f} "
            f"SUPPORTS={p[1]:.3f} "
            f"NEI={p[2]:.3f} | "
            f"{row['title']} | sentence={key[1]}{marker}"
        )
        print("   ", row["sentence"])

    print("Gold sentence in NLI Top5:",
          any(key in gold for _, key, _, _ in ranked[:5]))

conn.close()
