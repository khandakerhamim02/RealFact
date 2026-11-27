import json
import app

tests = [
    {
        "page": "Freezing-point depression",
        "sentence_id": "4"
    },
    {
        "page": "0°",
        "sentence_id": "6"
    },
    {
        "page": "Refrigerator",
        "sentence_id": "3"
    },
    {
        "page": "Enthalpy of fusion",
        "sentence_id": "16"
    }
]

claim = "Water freezes at zero degrees Celsius."

with app.connect() as con:
    for test in tests:
        row = con.execute("""
            SELECT page_title, sentence_id, sentence
            FROM evidence
            WHERE page_title = ? AND sentence_id = ?
            LIMIT 1
        """, (test["page"], test["sentence_id"])).fetchone()

        if row is None:
            print("\nNOT FOUND:", test)
            continue

        evidence = [{
            "evidence": row["sentence"],
            "page_title": row["page_title"],
            "sentence_id": row["sentence_id"]
        }]

        result, _ = app.nli(claim, evidence)

        print("\n" + "=" * 65)
        print("PAGE:", row["page_title"])
        print("SENTENCE:", row["sentence"])
        print("PREDICTION:", result["predictedLabel"])
        print("PROBABILITIES:")
        print(json.dumps(result["probabilities"], indent=2))
