import json
import numpy as np
import sqlite3
from sentence_transformers import CrossEncoder

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"
MODEL = "cross-encoder/nli-MiniLM2-L6-H768"
LABELS = ["REFUTES", "SUPPORTS", "NOT ENOUGH INFO"]

with open(SOURCE, encoding="utf-8") as f:
    data = {str(x["id"]): x for x in map(json.loads, f) if str(x["id"]) in {"85895", "124215"}}

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
model = CrossEncoder(MODEL, device="cpu")

for cid, item in data.items():
    claim = item["claim"]
    rows = []

    for group in item.get("gold_evidence", []):
        for ev in group:
            if len(ev) < 4:
                continue
            row = conn.execute("""
                SELECT page_title, sentence
                FROM evidence
                WHERE page_id = ? AND sentence_id = ?
                LIMIT 1
            """, (str(ev[2]), str(ev[3]))).fetchone()
            if row and dict(row) not in rows:
                rows.append(dict(row))

    if not rows:
        print("No gold evidence:", cid)
        continue

    combined = " ".join(
        row["page_title"] + ": " + row["sentence"]
        for row in rows
    )

    tests = [("Combined Gold Evidence", combined)]

    if cid == "124215":
        tests.append((
            "Title + Gold Evidence",
            rows[0]["page_title"] + ": " + rows[0]["sentence"]
        ))

    print("\n" + "=" * 70)
    print("ID:", cid)
    print("Claim:", claim)
    print("Gold:", item["gold_label"])

    for name, premise in tests:
        logits = np.asarray(model.predict([(premise, claim)]))
        logits = logits - np.max(logits, axis=1, keepdims=True)
        probs = np.exp(logits)
        probs /= probs.sum(axis=1, keepdims=True)

        p = probs[0]
        print("\nTest:", name)
        print("Premise:", premise)
        print("Prediction:", LABELS[int(np.argmax(p))])
        print("Probabilities:", {
            label: round(float(value), 4)
            for label, value in zip(LABELS, p)
        })

conn.close()
