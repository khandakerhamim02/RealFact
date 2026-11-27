import json
from pathlib import Path
from collections import Counter

OLD_FILE = Path("retrieval_v2_2_protected_expansion_98.json")
NEW_FILE = Path("retrieval_v2_2_1_ranked_expansion_98.json")
OUTPUT = Path("retrieval_v2_2_1_ranking_audit.json")


def evidence_key(item):
    return (str(item["page_id"]), str(item["sentence_id"]))


def gold_pairs(row):
    pairs = set()
    for group in row["gold_evidence"]:
        for pair in group:
            pairs.add((str(pair[0]), str(pair[1])))
    return pairs


def first_gold_rank(items, gold):
    for index, item in enumerate(items, start=1):
        if evidence_key(item) in gold:
            return index
    return None


def main():
    for path in (OLD_FILE, NEW_FILE):
        if not path.exists():
            raise FileNotFoundError(f"Missing file: {path}")

    old_data = json.loads(OLD_FILE.read_text(encoding="utf-8"))
    new_data = json.loads(NEW_FILE.read_text(encoding="utf-8"))

    old_rows = {row["id"]: row for row in old_data["results"]}
    new_rows = {row["id"]: row for row in new_data["results"]}

    common_ids = sorted(set(old_rows) & set(new_rows))

    if len(common_ids) != 98:
        raise RuntimeError(
            f"Expected 98 common claims, found {len(common_ids)}"
        )

    changed = 0
    improved = 0
    worsened = 0
    unchanged = 0
    missing_old = 0
    missing_new = 0
    rank_changes = []
    old_mrr = []
    new_mrr = []
    details = []

    for claim_id in common_ids:
        old_row = old_rows[claim_id]
        new_row = new_rows[claim_id]

        old_items = old_row["V2_2_top20"]
        new_items = new_row["top20"]

        old_keys = [evidence_key(x) for x in old_items]
        new_keys = [evidence_key(x) for x in new_items]

        if old_keys != new_keys:
            changed += 1

        gold = gold_pairs(old_row)

        old_rank = first_gold_rank(old_items, gold)
        new_rank = first_gold_rank(new_items, gold)

        if old_rank is None:
            missing_old += 1
        else:
            old_mrr.append(1 / old_rank)

        if new_rank is None:
            missing_new += 1
        else:
            new_mrr.append(1 / new_rank)

        if old_rank is None and new_rank is None:
            status = "missing_both"
            unchanged += 1
            delta = None
        elif old_rank is None:
            status = "improved"
            improved += 1
            delta = None
        elif new_rank is None:
            status = "worsened"
            worsened += 1
            delta = None
        elif new_rank < old_rank:
            status = "improved"
            improved += 1
            delta = old_rank - new_rank
        elif new_rank > old_rank:
            status = "worsened"
            worsened += 1
            delta = old_rank - new_rank
        else:
            status = "unchanged"
            unchanged += 1
            delta = 0

        if old_rank is not None and new_rank is not None:
            rank_changes.append(old_rank - new_rank)

        details.append({
            "id": claim_id,
            "claim": old_row["claim"],
            "order_changed": old_keys != new_keys,
            "old_first_gold_rank": old_rank,
            "new_first_gold_rank": new_rank,
            "rank_improvement": delta,
            "status": status
        })

    paired = [
        x for x in details
        if x["old_first_gold_rank"] is not None
        and x["new_first_gold_rank"] is not None
    ]

    mean_old_rank = (
        sum(x["old_first_gold_rank"] for x in paired) / len(paired)
        if paired else None
    )
    mean_new_rank = (
        sum(x["new_first_gold_rank"] for x in paired) / len(paired)
        if paired else None
    )

    summary = {
        "claims_compared": len(common_ids),
        "evidence_order_changed": changed,
        "evidence_order_unchanged": len(common_ids) - changed,
        "first_gold_rank_status": {
            "improved": improved,
            "worsened": worsened,
            "unchanged": unchanged,
            "missing_in_both": missing_old if missing_old == missing_new else None
        },
        "gold_found": {
            "V2_2": len(old_mrr),
            "V2_2_1": len(new_mrr)
        },
        "mean_first_gold_rank_paired_claims": {
            "V2_2": round(mean_old_rank, 3) if mean_old_rank is not None else None,
            "V2_2_1": round(mean_new_rank, 3) if mean_new_rank is not None else None
        },
        "MRR": {
            "V2_2": round(sum(old_mrr) / len(common_ids), 4),
            "V2_2_1": round(sum(new_mrr) / len(common_ids), 4)
        }
    }

    output = {
        "method": "V2.2 vs V2.2.1 Ranking Impact Audit",
        "summary": summary,
        "per_claim": details
    }

    OUTPUT.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== RANKING IMPACT AUDIT ==========")
    print(json.dumps(summary, indent=2))
    print(f"\nSaved: {OUTPUT}")

    print("\n========== SAMPLE CHANGED CLAIMS ==========")
    samples = [x for x in details if x["order_changed"]][:10]
    for item in samples:
        print(
            f'ID {item["id"]}: {item["status"]} | '
            f'Gold rank {item["old_first_gold_rank"]} -> '
            f'{item["new_first_gold_rank"]} | {item["claim"]}'
        )


if __name__ == "__main__":
    main()
