import json

base = r"..\python_service\\"

with open(base + "retrieval_v2_old_candidates_fair_evaluation.json", encoding="utf-8") as f:
    old = json.load(f)["results"]

with open(base + "retrieval_v3_spacy_candidate_evaluation_153.json", encoding="utf-8") as f:
    new = json.load(f)["results"]

old_map = {str(x["id"]): x for x in old}
new_map = {str(x["id"]): x for x in new}

old_only = []
new_only = []

for cid in old_map:
    a = old_map[cid]["matched"]
    b = new_map[cid]["matched"]

    if a and not b:
        old_only.append(cid)
    elif b and not a:
        new_only.append(cid)

print("Old-only matched:", len(old_only))
for cid in old_only:
    print(cid, "|", old_map[cid]["claim"])
    print("Gold:", old_map[cid]["gold_titles"])
    print("Old candidates:", old_map[cid]["candidates"])
    print("New candidates:", new_map[cid]["candidates"])

print("\nNew-only matched:", len(new_only))
for cid in new_only:
    print(cid, "|", new_map[cid]["claim"])
    print("Gold:", new_map[cid]["gold_titles"])
    print("New candidates:", new_map[cid]["candidates"])
