import json
from pathlib import Path

data = json.loads(
    Path("retrieval_v2_3_9_protected_or_expansion.json").read_text(encoding="utf-8")
)
gold_data = json.loads(
    Path("retrieval_v2_3_2_exact_page_id_audit.json").read_text(encoding="utf-8")
)

gold_by_id = {str(x["claim_id"]): x for x in gold_data["results"]}

print("\n========== V2.3.9 RESCUE RANK AUDIT ==========")

for item in data["claims"]:
    cid = str(item["id"])
    gold_pairs = set()

    for match in gold_by_id[cid].get("matches", []):
        for check in match.get("sentence_checks", []):
            if check.get("found"):
                gold_pairs.add((
                    str(match["page_id"]),
                    str(check["sentence_id"])
                ))

    combined = item["top50"]
    matches = []

    for rank, ev in enumerate(combined, 1):
        pair = (str(ev.get("page_id", "")), str(ev.get("sentence_id", "")))
        if pair in gold_pairs:
            matches.append((rank, ev))

    if matches:
        rank, ev = matches[0]
        print(
            f"\nID: {cid} | First Gold Rank: {rank}"
            f"\nGold Page: {ev.get('page_title')}"
            f"\nGold Sentence ID: {ev.get('sentence_id')}"
            f"\nCandidate Source: {ev.get('candidate_source', 'V1 protected evidence')}"
            f"\nEvidence: {ev.get('evidence', '')[:250]}"
        )
    else:
        print(f"\nID: {cid} | Gold not found in Top 50")

    print("Unique additions:", item["unique_additions"])

