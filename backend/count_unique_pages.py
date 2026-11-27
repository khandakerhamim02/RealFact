import sqlite3
import time

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

print("Starting distinct page count...")
start = time.perf_counter()

count = conn.execute(
    "SELECT COUNT(*) FROM (SELECT page_id FROM evidence GROUP BY page_id)"
).fetchone()[0]

elapsed = time.perf_counter() - start

print("Unique page IDs:", count)
print(f"Elapsed: {elapsed:.2f} seconds")

conn.close()
