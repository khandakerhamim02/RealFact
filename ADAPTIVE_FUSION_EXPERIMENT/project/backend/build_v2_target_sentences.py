import sqlite3
import json
import os

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
out = r"retrieval_v2_target_sentences.jsonl"

targets = [
    ("1076", "James_Jones_-LRB-basketball_player-RRB-"),
    ("1076", "NBA_playoffs"),
    ("85895", "Garden_State_-LRB-film-RRB-"),
    ("85895", "Sundance_Film_Festival"),
    ("80075", "Columbia_River"),
    ("80075", "Drainage_basin")
]

if os.path.exists(out):
    raise FileExistsError(f"Refusing to overwrite: {out}")

conn = sqlite3.connect(db)
records = []

for claim_id, page_id in targets:
    rows = conn.execute(
        "SELECT page_title, sentence, page_id, sentence_id "
        "FROM evidence WHERE page_title MATCH ?",
        ('"' + page_id.replace("_", " ").replace("-LRB-", "(").replace("-RRB-", ")") + '"',)
    ).fetchall()

    exact = [r for r in rows if r[2] == page_id]

    if not exact:
        print("FTS title lookup failed:", page_id)
        continue

    for title, sentence, pid, sid in exact:
        records.append({
            "claim_id": claim_id,
            "page_title": title,
            "page_id": pid,
            "sentence_id": sid,
            "sentence": sentence
        })

conn.close()

with open(out, "w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("Saved:", out)
print("Total sentences:", len(records))
for claim_id in ["1076", "85895", "80075"]:
    print(claim_id, "sentences:", sum(r["claim_id"] == claim_id for r in records))
