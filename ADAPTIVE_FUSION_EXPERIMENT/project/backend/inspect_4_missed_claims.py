import json

path = r"..\python_service\fever_rank1_evaluation_300.jsonl"

targets = {"80075", "93173", "30259", "124215"}

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if str(json.loads(line)["id"]) in targets]

for row in rows:
    print("\n" + "=" * 65)
    print("ID:", row["id"])
    print("Claim:", row["claim"])
    print("Gold label:", row["gold_label"])
    print("Gold evidence:")

    for group in row.get("gold_evidence", []):
        for item in group:
            print("  Page ID:", item[2], "| Sentence ID:", item[3])

    print("\nExisting retrieved evidence:")
    for item in row.get("api_response", {}).get("evidence", []):
        print(
            f"  Rank {item.get('rank')} | "
            f"{item.get('page_title')} | "
            f"{item.get('page_id')} | "
            f"Sentence {item.get('sentence_id')}"
        )
        print(" ", item.get("evidence"))

