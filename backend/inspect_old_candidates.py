import json

p = r"..\python_service\retrieval_v2_candidate_generator_test.json"

with open(p, encoding="utf-8") as f:
    data = json.load(f)

print("Total records:", len(data))
print("First record:")
print(json.dumps(data[0], ensure_ascii=False, indent=2))
