import sqlite3
import os

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

print("Database size:", round(os.path.getsize(db) / (1024 * 1024), 2), "MB")

for table in ["evidence", "evidence_data"]:
    try:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table} rows:", count)
    except sqlite3.Error as e:
        print(f"{table}:", e)

conn.close()
