import json

with open("retrieval_v2_2_protected_expansion_98.json", encoding="utf-8") as f:
    old = json.load(f)

with open("retrieval_v3_hybrid_retrieval_results_98.json", encoding="utf-8") as f:
    new = json.load(f)

old_map = {str(x["id"]): x for x in old["results"]}
new_map = {str(x["id"]): x for x in new["results"]}

def keys(items):
    return {
        (str(x["page_id"]), str(x["sentence_id"]))
        for x in items
    }

improved = []
regressed = []
same_hit_different_evidence = []

for cid, a in old_map.items():
    b = new_map.get(cid)
    if not b:
        continue

    gold_groups = [
        {tuple(map(str, pair)) for pair in group}
        for group in a["gold_evidence"]
    ]

    old_top20 = keys(a["V2_2_top20"])
    new_top20 = keys(b["V2_2_top20"])

    old_hit = any(group & old_top20 for group in gold_groups)
    new_hit = any(group & new_top20 for group in gold_groups)

    if new_hit and not old_hit:
        improved.append((cid, a["claim"]))
    elif old_hit and not new_hit:
        regressed.append((cid, a["claim"]))
    elif old_top20 != new_top20:
        same_hit_different_evidence.append((cid, a["claim"]))

print("Old claims:", len(old_map))
print("Hybrid claims:", len(new_map))
print("Newly recovered claims:", len(improved))
for x in improved:
    print("  ", x)

print("Previously recovered but now missed:", len(regressed))
for x in regressed:
    print("  ", x)

print("Same hit status, different Top-20 evidence:", len(same_hit_different_evidence))
for x in same_hit_different_evidence[:15]:
    print("  ", x)
