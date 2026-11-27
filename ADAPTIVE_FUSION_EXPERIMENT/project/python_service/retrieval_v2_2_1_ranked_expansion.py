import json
from pathlib import Path

INPUT = Path("retrieval_v2_2_protected_expansion_98.json")
OUTPUT = Path("retrieval_v2_2_1_ranked_expansion_98.json")


def evaluate(records, k):
    hits = complete = 0
    recalls = []

    for row in records:
        retrieved = {
            (str(x["page_id"]), str(x["sentence_id"]))
            for x in row["top20"][:k]
        }

        groups = [
            {(str(pair[0]), str(pair[1])) for pair in group}
            for group in row["gold_evidence"]
        ]

        if any(group & retrieved for group in groups):
            hits += 1

        if any(group.issubset(retrieved) for group in groups):
            complete += 1

        group_recalls = [
            len(group & retrieved) / len(group)
            for group in groups if group
        ]
        recalls.append(max(group_recalls) if group_recalls else 0.0)

    total = len(records)
    return {
        "k": k,
        "hit": hits,
        "hit_percent": round(hits / total * 100, 2),
        "complete": complete,
        "complete_percent": round(complete / total * 100, 2),
        "macro_gold_sentence_recall": round(sum(recalls) / total, 4)
    }


def main():
    if not INPUT.exists():
        raise FileNotFoundError(f"Missing input: {INPUT}")

    data = json.loads(INPUT.read_text(encoding="utf-8"))
    records = []

    for row in data["results"]:
        v1 = row["V1_top5"]
        additions = [
            x for x in row["V2_2_top20"]
            if x.get("source") != "V1"
        ]

        # Preserve V1 Top 5. Rank only the saved entity additions.
        additions.sort(key=lambda x: (
            -float(x.get("overlap", 0.0)),
            float(x.get("bm25_score", 999999)),
            str(x.get("page_title", "")),
            str(x.get("sentence_id", ""))
        ))

        top20 = v1 + additions
        records.append({
            "id": row["id"],
            "claim": row["claim"],
            "gold_evidence": row["gold_evidence"],
            "top20": top20[:20]
        })

    baseline = evaluate(records, 5)

    expected = data["V1_metrics"]
    if (
        baseline["hit"] != expected["hit"]
        or baseline["complete"] != expected["complete"]
    ):
        raise RuntimeError(
            "Evaluation consistency check failed. "
            f"Recomputed={baseline}, saved V1={expected}. "
            "Stopped to avoid reporting unreliable metrics."
        )

    print("\n========== V1 PROTECTED BASELINE ==========")
    print(json.dumps(baseline, indent=2))

    print("\n========== V2.2.1 RANKED EXPANSION ==========")
    metrics = {}
    for k in (5, 10, 20):
        metrics[str(k)] = evaluate(records, k)
        print(json.dumps(metrics[str(k)], indent=2))

    output = {
        "method": "V2.2.1 Ranked Entity Expansion",
        "ranking": "overlap descending, BM25 ascending",
        "evaluated": len(records),
        "v1_top5_preserved": True,
        "V1_metrics": baseline,
        "V2_2_1_metrics": metrics,
        "results": records
    }

    OUTPUT.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\nV1 Top 5 preserved: True")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
