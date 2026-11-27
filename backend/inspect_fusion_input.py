import json

path = "../python_service/fever_rank1_evaluation_300.jsonl"

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f]

row = next(r for r in rows if str(r["id"]) == "86222")

print("TOP-LEVEL KEYS:")
print(list(row.keys()))

print("\nAPI RESPONSE KEYS:")
print(list(row["api_response"].keys()))

print("\nML OBJECT:")
print(json.dumps(row["api_response"]["ml"], indent=2))

print("\nFIRST RETRIEVED EVIDENCE:")
print(json.dumps(row["api_response"]["evidence"][0], indent=2))
