import json
from pathlib import Path

v22 = json.loads(Path("retrieval_v2_2_protected_expansion_98.json").read_text(encoding="utf-8"))["results"]
candidate_data = json.loads(Path("retrieval_v2_candidate_generator_test.json").read_text(encoding="utf-8"))

by_id = {str(x["id"]): x for x in candidate_data}

for cid in ["24204", "211848"]:
    print("\n========== ID:", cid, "==========")

    record = next((x for x in v22 if str(x["id"]) == cid), None)

    if record:
        print("CLAIM:", record["claim"])
        print("V1 Top5 titles:", [x["page_title"] for x in record["V1_top5"]])
        print("V2.2 Top20 titles:", [x["page_title"] for x in record["V2_2_top20"]])
    else:
        print("Not found in V2.2")

    candidate = by_id.get(cid)
    print("Candidate record:", json.dumps(candidate, ensure_ascii=False, indent=2) if candidate else "NO RECORD")

