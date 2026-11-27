import json
from pathlib import Path

files = [
    "fever_rank1_evaluation_300.jsonl",
    "fever_frozen_evaluation.jsonl",
    "fever_frozen_evaluation_60.jsonl"
]

for filename in files:
    path = Path(filename)

    print("\n" + "=" * 70)
    print("FILE:", filename)

    if not path.exists():
        print("NOT FOUND")
        continue

    with path.open("r", encoding="utf-8") as f:
        first = json.loads(f.readline())

    print("TOP-LEVEL KEYS:", list(first.keys()))
    print("SAMPLE RECORD:")

    for key, value in first.items():
        if isinstance(value, (dict, list)):
            preview = json.dumps(value, ensure_ascii=False)
            print(f"{key}: {preview[:700]}")
        else:
            print(f"{key}: {value}")
