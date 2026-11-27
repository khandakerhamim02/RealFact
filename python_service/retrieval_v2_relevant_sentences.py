import app

with app.connect() as con:
    for page, terms in [
        ("Earth", ["orbit", "sun"]),
        ("Paris", ["capital"]),
        ("Water", ["freez", "freezing", "zero", "temperature"])
    ]:
        print("\n==========", page.upper(), "==========")

        conditions = " OR ".join(
            ["LOWER(sentence) LIKE ?" for _ in terms]
        )

        params = [page] + [f"%{term}%" for term in terms]

        rows = con.execute(f"""
            SELECT sentence_id, sentence
            FROM evidence
            WHERE page_title = ? AND ({conditions})
            ORDER BY CAST(sentence_id AS INTEGER)
            LIMIT 30
        """, params).fetchall()

        for row in rows:
            print(f"[{row['sentence_id']}] {row['sentence']}")
