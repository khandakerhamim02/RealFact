import re
import json
import app

def extract_subject_v2(claim):
    pattern = r"\b(?:is|are|was|were|has|have|does|do|did|had)\b"
    match = re.search(pattern, claim, flags=re.IGNORECASE)

    if not match:
        return []

    subject = claim[:match.start()].strip()
    subject = re.sub(r"^(the|a|an)\s+", "", subject, flags=re.IGNORECASE)
    subject = subject.strip(" ,.'\"")

    return [subject] if subject else []

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

old_empty = []
new_empty = []

for item in records:
    old = app.title_phrases(item["claim"])
    new = extract_subject_v2(item["claim"])

    if not old:
        old_empty.append(item)

    if not new:
        new_empty.append(item)

print("TOTAL CLAIMS:", len(records))
print("OLD EMPTY:", len(old_empty))
print("V2 EMPTY:", len(new_empty))
print("V2 EXTRACTED:", len(records) - len(new_empty))

print("\n========== OLD FAILURES / V2 RESULTS ==========")

for item in old_empty[:30]:
    print("\nCLAIM:", item["claim"])
    print("V2 SUBJECT:", extract_subject_v2(item["claim"]))

print("\n========== V2 STILL EMPTY ==========")

for item in new_empty[:20]:
    print("\nCLAIM:", item["claim"])

