import sqlite3
import time

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

targets = [
    ("James Jones", '"James Jones"', "James_Jones_-LRB-basketball_player-RRB-"),
    ("NBA playoffs", '"NBA playoffs"', "NBA_playoffs"),
    ("Garden State", '"Garden State"', "Garden_State_-LRB-film-RRB-"),
    ("Sundance Film Festival", '"Sundance Film Festival"', "Sundance_Film_Festival"),
    ("Columbia River", '"Columbia River"', "Columbia_River"),
    ("Drainage basin", '"Drainage basin"', "Drainage_basin")
]

for label, query, target_id in targets:
    start = time.perf_counter()

    rows = conn.execute(
        "SELECT page_title, page_id FROM evidence "
        "WHERE page_title MATCH ? "
        "GROUP BY page_id LIMIT 5000",
        (query,)
    ).fetchall()

    elapsed = (time.perf_counter() - start) * 1000
    found = [row for row in rows if row[1] == target_id]

    print(f"\n{label}: {elapsed:.2f} ms")
    print("Unique candidate pages:", len(rows))
    print("Exact target found:", bool(found))
    if found:
        print("Target:", found[0])

conn.close()
