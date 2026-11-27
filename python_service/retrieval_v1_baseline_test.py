import json
import app

claims = [
    "The Earth orbits the Sun.",
    "Paris is the capital of France.",
    "Water freezes at zero degrees Celsius."
]

results = []

for claim in claims:
    evidence = app.retrieve(claim, 5)

    item = {
        "claim": claim,
        "method": "Retrieval V1",
        "evidence": evidence
    }

    results.append(item)

    print("\n" + "=" * 70)
    print("CLAIM:", claim)

    for row in evidence:
        print(f"\nRank: {row['rank']}")
        print("Page:", row["page_title"])
        print("Sentence ID:", row["sentence_id"])
        print("Source:", row["retrieval_source"])
        print("Score:", row["retrieval_score"])
        print("Evidence:", row["evidence"])

with open("retrieval_v1_baseline_3.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print("\nSaved: retrieval_v1_baseline_3.json")
