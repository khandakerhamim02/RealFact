import sqlite3
import time

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

targets = [
    "James_Jones_-LRB-basketball_player-RRB-",
    "NBA_playoffs",
    "Garden_State_-LRB-film-RRB-",
    "Sundance_Film_Festival",
    "Columbia_River",
    "Drainage_basin"
]

conn = sqlite3.connect(db)

for page_id in targets:
    start = time.perf_counter()
    rows = conn.execute(
        "SELECT page_title, sentence_id, sentence FROM evidence WHERE page_id = ?",
        (page_id,)
    ).fetchall()
    elapsed = (time.perf_counter() - start) * 1000

    print(f"\n{page_id}")
    print(f"Sentences: {len(rows)} | Query: {elapsed:.2f} ms")

    for row in rows[:2]:
        print(f"  [{row[1]}] {row[2][:180]}")

conn.close()
