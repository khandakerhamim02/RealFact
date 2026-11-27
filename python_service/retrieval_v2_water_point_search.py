import app

queries = [
    '"freezing point" AND water',
    '"zero degrees Celsius"',
    '"32 degrees Fahrenheit"',
    '"0 °C" AND water',
    '"273.15 K" AND water'
]

with app.connect() as con:
    for query in queries:
        print("\n========== QUERY:", query, "==========")

        rows = con.execute("""
            SELECT page_title, sentence_id, sentence
            FROM evidence
            WHERE evidence MATCH ?
            ORDER BY bm25(evidence)
            LIMIT 10
        """, (query,)).fetchall()

        for row in rows:
            print(f"\nPAGE: {row['page_title']}")
            print(f"ID: {row['sentence_id']}")
            print(f"EVIDENCE: {row['sentence']}")
