import json
import app

tests = [
    {
        "claim": "The Earth orbits the Sun.",
        "page": "Earth",
        "sentence_id": "6"
    },
    {
        "claim": "Paris is the capital of France.",
        "page": "Paris",
        "sentence_id": "0"
    },
    {
        "claim": "Water freezes at zero degrees Celsius.",
        "page": "0C",
        "sentence_id": "2"
    }
]

with app.connect() as con:
    for test in tests:
        row = con.execute("""
            SELECT page_title, sentence_id, sentence
            FROM evidence
            WHERE page_title = ? AND sentence_id = ?
            LIMIT 1
        """, (test["page"], test["sentence_id"])).fetchone()

        if row is None:
            print("\nERROR: Evidence not found:", test["page"])
            continue

        evidence = [{
            "evidence": row["sentence"],
            "page_title": row["page_title"],
            "sentence_id": row["sentence_id"]
        }]

        result, rows = app.nli(test["claim"], evidence)

        print("\n" + "=" * 65)
        print("CLAIM:", test["claim"])
        print("PAGE:", row["page_title"])
        print("EVIDENCE:", row["sentence"])
        print("NLI RESULT:")
        print(json.dumps(result, indent=2))
