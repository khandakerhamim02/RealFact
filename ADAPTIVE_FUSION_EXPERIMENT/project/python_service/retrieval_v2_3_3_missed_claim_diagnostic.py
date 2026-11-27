import json
from pathlib import Path

missed = json.loads(Path("retrieval_v2_3_missed_claims.json").read_text(encoding="utf-8"))["claims"]
v22 = json.loads(Path("retrieval_v2_2_protected_expansion_98.json").read_text(encoding="utf-8"))["results"]
v221 = json.loads(Path("retrieval_v2_2_1_ranked_expansion_98.json").read_text(encoding="utf-8"))["results"]

def flatten_gold(groups):
    output = set()
    for group in groups or []:
        for item in group:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                output.add((str(item[0]), str(item[1])))
    return output

def inspect(items, gold):
    exact = []
    page_hits = []
    for rank, item in enumerate(items, 1):
        key = (str(item.get("page_id", "")), str(item.get("sentence_id", "")))
        if key in gold:
            exact.append((rank, item))
        if key[0] in {x[0] for x in gold}:
            page_hits.append((rank, item))
    return exact, page_hits

def show_item(hit):
    rank, item = hit
    return {
        "rank": rank,
        "page_title": item.get("page_title"),
        "page_id": item.get("page_id"),
        "sentence_id": item.get("sentence_id"),
        "source": item.get("source"),
        "candidate": item.get("candidate"),
        "evidence": item.get("evidence")
    }

v22_by_id = {str(x["id"]): x for x in v22}
v221_by_id = {str(x["id"]): x for x in v221}

report = []

for claim in missed:
    cid = str(claim["id"])
    a = v22_by_id.get(cid)
    b = v221_by_id.get(cid)

    if not a or not b:
        print("MISSING RESULT:", cid)
        continue

    gold = flatten_gold(a.get("gold_evidence"))
    old_items = a.get("V1_top5", [])
    new_items = a.get("V2_2_top20", [])
    ranked_items = b.get("top20", [])

    old_exact, old_pages = inspect(old_items, gold)
    new_exact, new_pages = inspect(new_items, gold)
    ranked_exact, ranked_pages = inspect(ranked_items, gold)

    record = {
        "id": claim["id"],
        "claim": claim["claim"],
        "gold_pairs": sorted(gold),
        "candidates": claim.get("candidates", []),
        "V1": {
            "exact_gold_hits": [show_item(x) for x in old_exact],
            "gold_page_hits": [show_item(x) for x in old_pages]
        },
        "V2_2": {
            "exact_gold_hits": [show_item(x) for x in new_exact],
            "gold_page_hits": [show_item(x) for x in new_pages]
        },
        "V2_2_1": {
            "exact_gold_hits": [show_item(x) for x in ranked_exact],
            "gold_page_hits": [show_item(x) for x in ranked_pages]
        }
    }
    report.append(record)

output = {
    "purpose": "Diagnose exact Gold sentence retrieval versus Gold page retrieval for 13 missed claims",
    "claims_checked": len(report),
    "exact_gold_sentence_recovered": sum(
        bool(x["V2_2"]["exact_gold_hits"]) for x in report
    ),
    "gold_page_recovered": sum(
        bool(x["V2_2"]["gold_page_hits"]) for x in report
    ),
    "results": report
}

Path("retrieval_v2_3_3_missed_claim_diagnostic.json").write_text(
    json.dumps(output, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("\n========== V2.3.3 DIAGNOSTIC ==========")
print("Claims checked:", output["claims_checked"])
print("V2.2 exact Gold sentence recovered:",
      output["exact_gold_sentence_recovered"], "/", len(report))
print("V2.2 Gold page recovered:",
      output["gold_page_recovered"], "/", len(report))

for x in report:
    print("\nID:", x["id"], "|", x["claim"])
    for version in ["V1", "V2_2", "V2_2_1"]:
        print(
            version,
            "| exact Gold sentence:", len(x[version]["exact_gold_hits"]),
            "| Gold page:", len(x[version]["gold_page_hits"])
        )

print("\nSaved: retrieval_v2_3_3_missed_claim_diagnostic.json")
