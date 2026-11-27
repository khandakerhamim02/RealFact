import app

patterns = [
    "%water freezes%",
    "%water freeze%",
    "%water turns to ice%",
    "%freezing point of pure water%",
    "%freezing point of water%",
    "%0 degrees Celsius%",
    "%0 ° C%"
]

with app.connect() as con:
    seen = set()

    for pattern in patterns:
        rows = con.execute("""
            SELECT page_title, sentence_id, sentence
            FROM evidence
            WHERE LOWER(sentence) LIKE LOWER(?)
            ORDER BY page_title
            LIMIT 30
        """, (pattern,)).fetchall()

        for row in rows:
            key = (row["page_title"], row["sentence_id"])
            if key in seen:
                continue
            seen.add(key)

            print("\nPAGE:", row["page_title"])
            print("ID:", row["sentence_id"])
            print("SENTENCE:", row["sentence"])

    print("\nTOTAL UNIQUE SENTENCES:", len(seen))
