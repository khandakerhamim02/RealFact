import json

p = r"..\python_service\retrieval_v2_spacy_gold_entity_evaluation.json"

with open(p, encoding="utf-8") as f:
    data = json.load(f)

print("Data type:", type(data).__name__)
print("Top-level keys:", list(data.keys()) if isinstance(data, dict) else "Not a dictionary")

if isinstance(data, dict):
    for key, value in data.items():
        print("\nKEY:", key)
        print("TYPE:", type(value).__name__)
        print("VALUE PREVIEW:", str(value)[:1500])
