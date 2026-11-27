import sqlite3
import time

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)
cur = conn.cursor()

start = time.time()

cur.execute("""
    SELECT page_title, page_id, sentence_id, sentence
    FROM evidence
    WHERE page_title MATCH ?
      AND page_id = ?
    ORDER BY CAST(sentence_id AS INTEGER)
    LIMIT 30
""", ('"Life"', "Life"))

rows = cur.fetchall()

print("Exact Life page rows:", len(rows))
print("Time:", round(time.time() - start, 2), "seconds")

for title, page_id, sid, sentence in rows:
    print(f"\nSentence {sid}: {sentence}")

conn.close()
