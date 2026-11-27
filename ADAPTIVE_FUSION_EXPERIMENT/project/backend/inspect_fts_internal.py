import sqlite3

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

for table in ["evidence", "evidence_data"]:
    print(f"\n--- {table} ---")
    for row in conn.execute(f"PRAGMA table_info({table})"):
        print(row)

print("\nFTS CONFIG:")
for row in conn.execute("SELECT * FROM evidence_config"):
    print(row)

conn.close()
