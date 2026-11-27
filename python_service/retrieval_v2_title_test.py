import app

subjects = ["earth", "paris", "water"]

with app.connect() as con:
    for subject in subjects:
        print("\n==========", subject.upper(), "==========")

        rows = con.execute("""
            SELECT DISTINCT page_title
            FROM evidence
            WHERE page_title MATCH ?
            LIMIT 15
        """, ('"' + subject + '"',)).fetchall()

        print("Matching titles:", len(rows))

        for row in rows:
            print("-", row["page_title"])
