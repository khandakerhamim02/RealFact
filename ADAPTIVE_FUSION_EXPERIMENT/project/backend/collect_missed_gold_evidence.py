import sqlite3
import time

db = r"C:\FEVER_CACHE\wikipedia_bm25_full.db"

targets = [
    ("124215", "Manchester by the Sea", "Manchester_by_the_Sea_-LRB-film-RRB-"),
    ("30259", "Life", "Life"),
    ("93173", "The Fame", "The_Fame"),
    ("80075", "Columbia River", "Columbia_River"),
    ("80075", "Drainage basin", "Drainage_basin")
]

# Correct database path
db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

conn = sqlite3.connect(db)
cur = conn.cursor()

for cid, phrase, page_id in targets:
    start = time.time()

    cur.execute("""
        SELECT page_title, page_id, sentence_id, sentence
        FROM evidence
        WHERE page_title MATCH ?
          AND page_id = ?
        ORDER BY CAST(sentence_id AS INTEGER)
    """, ('"' + phrase.replace('"', '""') + '"', page_id))

    rows = cur.fetchall()

    print("\n" + "=" * 65)
    print("CLAIM ID:", cid, "| TARGET:", phrase)
    print("Sentences found:", len(rows))
    print("Time:", round(time.time() - start, 2), "seconds")

    for title, pid, sid, sentence in rows:
        print(f"\n[{sid}] {sentence}")

conn.close()
