import re
import json
import app

def extract_subject_v2(claim):
    pattern = r"\b(?:is|are|was|were|has|have|does|do|did|had)\b"
    match = re.search(pattern, claim, flags=re.IGNORECASE)

    if match:
        subject = claim[:match.start()].strip()
        subject = re.sub(r"^(the|a|an)\s+", "", subject, flags=re.IGNORECASE)
        subject = subject.strip(" ,.'\"")
        if subject:
            return [subject]

    return []

def extract_subject_hybrid(claim):
    new_result = extract_subject_v2(claim)

    if new_result:
        return new_result

    return app.title_phrases(claim)

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

results = []

for item in records:
    old = app.title_phrases(item["claim"])
    v2 = extract_subject_v2(item["claim"])
    hybrid = extract_subject_hybrid(item["claim"])

    results.append({
        "id": item["id"],
        "claim": item["claim"],
        "old": old,
        "v2": v2,
        "hybrid": hybrid
    })

old_empty = sum(not x["old"] for x in results)
v2_empty = sum(not x["v2"] for x in results)
hybrid_empty = sum(not x["hybrid"] for x in results)

print("TOTAL:", len(results))
print("OLD EMPTY:", old_empty)
print("V2 EMPTY:", v2_empty)
print("HYBRID EMPTY:", hybrid_empty)
print("HYBRID EXTRACTED:", len(results) - hybrid_empty)

print("\n========== HYBRID EXAMPLES ==========")

for item in results[:20]:
    print("\nCLAIM:", item["claim"])
    print("OLD:", item["old"])
    print("V2:", item["v2"])
    print("HYBRID:", item["hybrid"])

with open("retrieval_v2_hybrid_subject_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print("\nSaved: retrieval_v2_hybrid_subject_results.json")
