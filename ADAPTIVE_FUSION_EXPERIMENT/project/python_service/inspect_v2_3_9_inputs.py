import json
from pathlib import Path

files = [
    "fever_rank1_evaluation_300.jsonl",
    "retrieval_v2_3_2_exact_page_id_audit.json",
    "retrieval_v2_3_missed_claims.json"
]

for name in files:
    path = Path(name)
    print("\n==========", name, "==========")

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    if name.endswith(".jsonl"):
        with path.open(encoding="utf-8") as f:
            record = json.loads(next(line for line in f if line.strip()))
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        key = "results" if "results" in data else "claims"
        record = data[key][0]

    print("Top-level keys:", list(record.keys()))

    if "api_response" in record:
        response = record["api_response"]
        print("API response keys:", list(response.keys()))
        evidence = response.get("evidence", [])
        print("Evidence count:", len(evidence))
        if evidence:
            print("First evidence item:", json.dumps(
                evidence[0], ensure_ascii=False, indent=2
            )[:1500])

    if "matches" in record:
        print("Gold match sample:", json.dumps(
            record["matches"][0] if record["matches"] else {},
            ensure_ascii=False, indent=2
        )[:1500])

    if "candidates" in record:
        print("Candidate sample:", json.dumps(
            record["candidates"], ensure_ascii=False, indent=2
        )[:1500])
