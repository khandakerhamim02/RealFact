import json
from pathlib import Path

v39 = json.loads(Path("retrieval_v2_3_9_protected_or_expansion.json").read_text(encoding="utf-8"))
v310 = json.loads(Path("retrieval_v2_3_10_1_corrected_reranking.json").read_text(encoding="utf-8"))
gold_data = json.loads(Path("retrieval_v2_3_2_exact_page_id_audit.json").read_text(encoding="utf-8"))

gold_by_id = {str(x["claim_id"]): x for x in gold_data["results"]}

def first_gold_rank(item, gold_pairs):
    for rank, ev in enumerate(item["top50"], 1):
        pair = (str(ev.get("page_id", "")), str(ev.get("sentence_id", "")))
        if pair in gold_pairs:
            return rank, ev
    return None, None

print("\n========== V2.3.9 vs V2.3.10.1 RANK COMPARISON ==========")

for old, new in zip(v39["claims"], v310["claims"]):
    cid = str(old["id"])
    gold_pairs = set()

    for match in gold_by_id[cid].get("matches", []):
        for check in match.get("sentence_checks", []):
            if check.get("found"):
                gold_pairs.add((str(match["page_id"]), str(check["sentence_id"])))

    old_rank, _ = first_gold_rank(old, gold_pairs)
    new_rank, new_ev = first_gold_rank(new, gold_pairs)

    if old_rank is None and new_rank is None:
        status = "NO GOLD IN EITHER TOP50"
    elif old_rank is None:
        status = "NEWLY RECOVERED"
    elif new_rank is None:
        status = "REGRESSION"
    elif new_rank < old_rank:
        status = "IMPROVED"
    elif new_rank > old_rank:
        status = "WORSENED"
    else:
        status = "UNCHANGED"

    print(
        f"ID {cid} | V2.3.9: {old_rank} | V2.3.10.1: {new_rank} | {status}"
    )
    if new_ev:
        print("  Source:", new_ev.get("candidate_source", "V1 protected"))
        print("  Evidence:", new_ev.get("evidence", "")[:160])

