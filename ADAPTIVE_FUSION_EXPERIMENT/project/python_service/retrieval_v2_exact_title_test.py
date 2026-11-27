import app

subjects = ["Earth", "Paris", "Water"]

with app.connect() as con:
    for subject in subjects:
        rows = con.execute("""
            SELECT DISTINCT page_title
            FROM evidence
            WHERE page_title = ?
            LIMIT 10
        """, (subject,)).fetchall()

        print("\nSubject:", subject)
        print("Exact title matches:", len(rows))

        for row in rows:
            print("-", row["page_title"])
