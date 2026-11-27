import json

path = "pilot_30_v3_results.jsonl"

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

print("Total rows:", len(rows))

if rows:
    print("\nAvailable fields:")
    print(list(rows[0].keys()))

    print("\nFirst row:")
    print(json.dumps(rows[0], indent=2, ensure_ascii=False))
