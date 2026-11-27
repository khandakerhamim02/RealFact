import json

p = r"..\python_service\retrieval_v2_spacy_gold_entity_evaluation.json"

with open(p, encoding="utf-8") as f:
    data = json.load(f)

print("Summary:")
for k, v in data.items():
    if k != "results":
        print(k, ":", v)

print("\nFirst 3 evaluation records:")
for row in data["results"][:3]:
    print(json.dumps(row, ensure_ascii=False, indent=2))
