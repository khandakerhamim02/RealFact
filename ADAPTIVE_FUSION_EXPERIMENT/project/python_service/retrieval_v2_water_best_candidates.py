import json
import app

claim = "Water freezes at zero degrees Celsius."

tests = [
    ("Winter swimming", "3"),
    ("Freezing-point depression", "4"),
    ("Celsius", "7"),
    ("Fahrenheit", "5")
]

with app.connect() as con:
    for page, sentence_id in tests:
        row = con.execute("""
            SELECT page_title, sentence_id, sentence
            FROM evidence
            WHERE page_title = ? AND sentence_id = ?
            LIMIT 1
        """, (page, sentence_id)).fetchone()

        if row is None:
            print("\nNOT FOUND:", page, sentence_id)
            continue

        result, _ = app.nli(
            claim,
            [{"evidence": row["sentence"]}]
        )

        print("\n" + "=" * 65)
        print("PAGE:", row["page_title"])
        print("EVIDENCE:", row["sentence"])
        print("PREDICTION:", result["predictedLabel"])
        print("PROBABILITIES:")
        print(json.dumps(result["probabilities"], indent=2))
