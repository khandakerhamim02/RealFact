import sqlite3

db = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
conn = sqlite3.connect(db)

print("INDEXES:")
for row in conn.execute("PRAGMA index_list(evidence)"):
    print(row)

print("\nQUERY PLAN:")
for row in conn.execute(
    "EXPLAIN QUERY PLAN SELECT page_title, sentence_id, sentence FROM evidence WHERE page_id = ?",
    ("NBA_playoffs",)
):
    print(row)

conn.close()
