import json
import numpy as np
import sqlite3
from sentence_transformers import CrossEncoder

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"
MODEL_NAME = "cross-encoder/nli-MiniLM2-L6-H768"

TARGETS = {"85895", "124215"}
LABELS = ["REFUTES", "SUPPORTS", "NOT ENOUGH INFO"]

with open(SOURCE, encoding="utf-8") as f:
    source = {
        str(json.loads(x)["id"]): json.loads(x)
        for x in f if x.strip()
    }

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
model = CrossEncoder(MODEL_NAME, device="cpu")

for cid in sorted(TARGETS):
    item = source[cid]
    claim = item["claim"]
    gold_label = item["gold_label"]

    print("\n" + "=" * 75)
    print("ID:", cid)
    print("CLAIM:", claim)
    print("GOLD LABEL:", gold_label)

    gold_keys = {
        (str(ev[2]), str(ev[3]))
        for group in item.get("gold_evidence", [])
        for ev in group
        if len(ev) >= 4
    }

    evidence = []

    for page_id, sentence_id in sorted(gold_keys):
        row = conn.execute("""
            SELECT page_title, page_id, sentence_id, sentence
            FROM evidence
            WHERE page_id = ? AND sentence_id = ?
            LIMIT 1
        """, (page_id, sentence_id)).fetchone()

        if row is None:
            print("\nGOLD EVIDENCE NOT FOUND:", page_id, sentence_id)
            continue

        evidence.append(dict(row))

    print("Gold evidence found:", len(evidence), "/", len(gold_keys))

    if not evidence:
        continue

    pairs = [(x["sentence"], claim) for x in evidence]

    logits = np.asarray(
        model.predict(pairs, batch_size=8, show_progress_bar=False)
    )

    logits = logits - np.max(logits, axis=1, keepdims=True)
    probs = np.exp(logits)
    probs = probs / probs.sum(axis=1, keepdims=True)

    for index, (row, p) in enumerate(zip(evidence, probs), 1):
        prediction = LABELS[int(np.argmax(p))]

        print("\nGOLD EVIDENCE", index)
        print("Page:", row["page_title"])
        print("Sentence ID:", row["sentence_id"])
        print("Sentence:", row["sentence"])
        print("NLI prediction:", prediction)
        print("REFUTES:", round(float(p[0]), 4))
        print("SUPPORTS:", round(float(p[1]), 4))
        print("NOT ENOUGH INFO:", round(float(p[2]), 4))

conn.close()

