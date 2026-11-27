import app

pages = ["Earth", "Paris", "Water"]

with app.connect() as con:
    for page in pages:
        print("\n==========", page.upper(), "==========")

        rows = con.execute("""
            SELECT sentence_id, sentence
            FROM evidence
            WHERE page_title = ?
            ORDER BY CAST(sentence_id AS INTEGER)
            LIMIT 10
        """, (page,)).fetchall()

        for row in rows:
            print(f"[{row['sentence_id']}] {row['sentence']}")
