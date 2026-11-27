import json
from pathlib import Path

data = json.loads(
    Path("retrieval_v2_2_protected_expansion_98.json").read_text(encoding="utf-8")
)

for record in data["results"][:2]:
    print("\n========== CLAIM ==========")
    print("ID:", record["id"])
    print("Claim:", record["claim"])

    for key in ["V1_top5", "V2_2_top20", "gold_evidence"]:
        print(f"\n--- {key} ---")
        print(json.dumps(record.get(key), ensure_ascii=False, indent=2)[:3500])

