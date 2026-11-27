import json
import time
import app

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

claim = records[0]["claim"]
phrases = app.title_phrases(claim)

print("CLAIM:", claim)
print("TITLE PHRASES:", phrases)

with app.connect() as con:
    for phrase in phrases:
        query = f'page_title:"{phrase.replace(chr(34), chr(34)*2)}"'

        start = time.perf_counter()

        rows = con.execute("""
            SELECT DISTINCT page_title
            FROM evidence
            WHERE evidence MATCH ?
              AND page_title = ?
            LIMIT 5
        """, (query, phrase)).fetchall()

        elapsed = time.perf_counter() - start

        print("\nPHRASE:", phrase)
        print("MATCHED:", [row["page_title"] for row in rows])
        print("TIME:", round(elapsed, 3), "seconds")
