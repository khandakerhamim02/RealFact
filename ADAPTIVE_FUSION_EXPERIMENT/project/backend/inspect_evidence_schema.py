import sqlite3

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

print("COLUMNS:")
for row in conn.execute("PRAGMA table_info(evidence)"):
    print(row)

print("\nSAMPLE RECORDS:")
for row in conn.execute("SELECT page_title, sentence, page_id, sentence_id FROM evidence LIMIT 3"):
    print(row)

conn.close()
