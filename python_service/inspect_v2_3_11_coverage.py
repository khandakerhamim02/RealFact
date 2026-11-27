import json
from pathlib import Path

files = [
    ("retrieval_v2_2_protected_expansion_98.json", "results"),
    ("retrieval_v2_2_1_ranked_expansion_98.json", "results"),
    ("retrieval_v2_candidate_generator_test.json", None),
    ("retrieval_v2_3_10_1_corrected_reranking.json", "claims")
]

for filename, key in files:
    print("\n==========", filename, "==========")
    data = json.loads(Path(filename).read_text(encoding="utf-8"))

    if isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))
        records = data.get(key, []) if key else data
    else:
        records = data

    print("Records:", len(records))

    if records:
        first = records[0]
        print("First record keys:", list(first.keys()))
        print("First ID:", first.get("id"))
        if "candidates" in first:
            print("Candidate count:", len(first["candidates"]))
        if "evidence" in first:
            print("Evidence count:", len(first["evidence"]))
        if "top20" in first:
            print("Top20 count:", len(first["top20"]))
        if "top50" in first:
            print("Top50 count:", len(first["top50"]))

