import json
from pathlib import Path

FILE = Path("retrieval_v2_2_1_ranking_audit.json")
CANDIDATES = Path("retrieval_v2_candidate_generator_test.json")
OUTPUT = Path("retrieval_v2_3_missed_claims.json")

audit = json.loads(FILE.read_text(encoding="utf-8"))
candidate_data = json.loads(CANDIDATES.read_text(encoding="utf-8"))

candidate_map = {str(x["id"]): x for x in candidate_data}

missed = [
    x for x in audit["per_claim"]
    if x["new_first_gold_rank"] is None
]

results = []

for item in missed:
    source = candidate_map.get(str(item["id"]), {})

    results.append({
        "id": item["id"],
        "claim": item["claim"],
        "old_first_gold_rank": item["old_first_gold_rank"],
        "new_first_gold_rank": item["new_first_gold_rank"],
        "candidates": source.get("candidates", []),
        "phrases": source.get("phrases", [])
    })

output = {
    "total_missed": len(results),
    "claims": results
}

OUTPUT.write_text(
    json.dumps(output, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("========== V2.3 MISSED CLAIMS ==========")
print("Total missed:", len(results))

for item in results:
    print("\nID:", item["id"])
    print("Claim:", item["claim"])
    print("Candidates:", item["candidates"][:8])

print("\nSaved:", OUTPUT)
