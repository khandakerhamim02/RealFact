import json

base = r"..\python_service\\"

with open(base + "retrieval_v2_candidate_generator_test.json", encoding="utf-8") as f:
    old = json.load(f)

with open(base + "retrieval_v3_spacy_candidate_generator_153.json", encoding="utf-8") as f:
    new = json.load(f)

old_map = {str(x["id"]): x for x in old}
new_map = {str(x["id"]): x for x in new}

hybrid = []
added = 0

for cid, old_row in old_map.items():
    new_row = new_map[cid]

    candidates = []
    seen = set()

    for item in old_row["candidates"]:
        phrase = item["text"]
        key = phrase.casefold()
        if key not in seen:
            candidates.append({"text": phrase, "source": item["source"]})
            seen.add(key)

    for item in new_row["candidates"]:
        phrase = item if isinstance(item, str) else item["text"]
        key = phrase.casefold()
        if key not in seen:
            candidates.append({"text": phrase, "source": "spacy_v3"})
            seen.add(key)
            added += 1

    hybrid.append({
        "id": old_row["id"],
        "claim": old_row["claim"],
        "candidates": candidates
    })

output = base + "retrieval_v3_hybrid_candidate_generator_153.json"

with open(output, "w", encoding="utf-8") as f:
    json.dump(hybrid, f, ensure_ascii=False, indent=2)

print("Claims:", len(hybrid))
print("New candidates added:", added)
print("Total hybrid candidates:", sum(len(x["candidates"]) for x in hybrid))
print("Saved:", output)
