import sqlite3
import time

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

targets = [
    ("124215", "Manchester by the Sea", "Manchester_by_the_Sea_-LRB-film-RRB-"),
    ("30259", "Life", "Life"),
    ("93173", "The Fame", "The_Fame"),
    ("80075", "Columbia River", "Columbia_River"),
    ("80075", "Drainage basin", "Drainage_basin")
]

conn = sqlite3.connect(DB)
cur = conn.cursor()

for cid, phrase, target_id in targets:
    print("\n" + "=" * 65)
    print("Claim ID:", cid, "| Target:", phrase)

    start = time.time()

    try:
        query = '"' + phrase.replace('"', '""') + '"'

        cur.execute("""
            SELECT page_title, page_id, sentence_id, sentence
            FROM evidence
            WHERE page_title MATCH ?
            LIMIT 5000
        """, (query,))

        rows = cur.fetchall()
        exact = [r for r in rows if r[1] == target_id]

        print("FTS candidates:", len(rows))
        print("Exact target page sentences:", len(exact))
        print("Search time:", round(time.time() - start, 2), "seconds")

        for title, page_id, sid, sentence in exact[:30]:
            print(f"\nSentence {sid}: {sentence}")

    except Exception as e:
        print("ERROR:", repr(e))

conn.close()
