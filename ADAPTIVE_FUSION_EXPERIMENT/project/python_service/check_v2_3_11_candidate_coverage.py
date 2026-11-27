import json
from pathlib import Path

v22 = json.loads(
    Path("retrieval_v2_2_protected_expansion_98.json").read_text(encoding="utf-8")
)["results"]

candidate_data = json.loads(
    Path("retrieval_v2_candidate_generator_test.json").read_text(encoding="utf-8")
)

candidates_by_id = {str(x["id"]): x for x in candidate_data}

matched = 0
missing = []

for item in v22:
    cid = str(item["id"])
    candidate = candidates_by_id.get(cid)

    if candidate and candidate.get("candidates"):
        matched += 1
    else:
        missing.append(cid)

print("\n========== V2.3.11 CANDIDATE COVERAGE ==========")
print("V2.2 verifiable claims:", len(v22))
print("Claims with candidates:", matched)
print("Claims without candidates:", len(missing))
print("Missing IDs:", missing)

print("\nFirst V2.2 record:")
print(json.dumps(v22[0], ensure_ascii=False, indent=2)[:2500])

