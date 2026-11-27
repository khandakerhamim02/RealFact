import sqlite3
import time

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

queries = [
    ("page_id MATCH", 'SELECT page_title, sentence_id FROM evidence WHERE page_id MATCH ?', '"NBA_playoffs"'),
    ("page_title MATCH", 'SELECT page_title, sentence_id FROM evidence WHERE page_title MATCH ?', '"NBA playoffs"')
]

for name, sql, value in queries:
    print("\n" + name)
    try:
        plan = conn.execute("EXPLAIN QUERY PLAN " + sql, (value,)).fetchall()
        print("Plan:", plan)

        start = time.perf_counter()
        rows = conn.execute(sql + " LIMIT 5", (value,)).fetchall()
        elapsed = (time.perf_counter() - start) * 1000

        print("Rows:", rows[:3])
        print(f"Time: {elapsed:.2f} ms")
    except Exception as e:
        print("Error:", e)

conn.close()
