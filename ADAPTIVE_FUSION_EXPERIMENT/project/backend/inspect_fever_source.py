import json

path = r"..\python_service\fever_rank1_evaluation_300.jsonl"

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

print("Total records:", len(rows))

if rows:
    print("\nAvailable fields:")
    print(list(rows[0].keys()))

    print("\nFirst record:")
    print(json.dumps(rows[0], indent=2, ensure_ascii=False))

