import sqlite3
import time
import re

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

targets = [
    ("James Jones", '"James Jones"'),
    ("NBA playoffs", '"NBA playoffs"'),
    ("Garden State", '"Garden State"'),
    ("Sundance Film Festival", '"Sundance Film Festival"'),
    ("Columbia River", '"Columbia River"'),
    ("Drainage basin", '"Drainage basin"')
]

conn = sqlite3.connect(db)

def normalize(text):
    text = text.replace("-LRB-", "(").replace("-RRB-", ")")
    return re.sub(r"\s+", " ", text.lower()).strip()

for label, query in targets:
    start = time.perf_counter()
    rows = conn.execute(
        "SELECT page_title, page_id, sentence_id FROM evidence WHERE page_title MATCH ? LIMIT 100",
        (query,)
    ).fetchall()
    elapsed = (time.perf_counter() - start) * 1000

    matches = [r for r in rows if label.lower() in normalize(r[0])]

    print(f"\n{label}: {elapsed:.2f} ms")
    print("FTS rows:", len(rows), "| Candidate title matches:", len(matches))
    for row in matches[:5]:
        print(row)

conn.close()
