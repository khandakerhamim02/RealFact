import json
import app

tests = [
    {
        "name": "CLEAR ENTAILMENT",
        "evidence": "A man is eating a pizza.",
        "claim": "A man is eating food."
    },
    {
        "name": "CLEAR CONTRADICTION",
        "evidence": "A man is eating a pizza.",
        "claim": "A man is not eating anything."
    },
    {
        "name": "CLEAR NEUTRAL",
        "evidence": "A man is eating a pizza.",
        "claim": "A man is wearing a blue shirt."
    },
    {
        "name": "WATER CLAIM",
        "evidence": "The freezing point of pure water is 0 degrees Celsius.",
        "claim": "Water freezes at zero degrees Celsius."
    }
]

for test in tests:
    evidence = [{"evidence": test["evidence"]}]
    result, _ = app.nli(test["claim"], evidence)

    print("\n" + "=" * 60)
    print(test["name"])
    print("EVIDENCE:", test["evidence"])
    print("CLAIM:", test["claim"])
    print("PREDICTION:", result["predictedLabel"])
    print("PROBABILITIES:")
    print(json.dumps(result["probabilities"], indent=2))
