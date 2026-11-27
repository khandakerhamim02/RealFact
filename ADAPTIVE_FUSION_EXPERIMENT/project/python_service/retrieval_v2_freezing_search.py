import app

with app.connect() as con:
    rows = con.execute("""
        SELECT page_title, sentence_id, sentence
        FROM evidence
        WHERE evidence MATCH 'freez*'
          AND LOWER(page_title) LIKE '%water%'
        ORDER BY bm25(evidence)
        LIMIT 40
    """).fetchall()

    print("Total matching results:", len(rows))

    for row in rows:
        print(
            f"\nPAGE: {row['page_title']}"
            f"\nSENTENCE ID: {row['sentence_id']}"
            f"\nEVIDENCE: {row['sentence']}"
        )
