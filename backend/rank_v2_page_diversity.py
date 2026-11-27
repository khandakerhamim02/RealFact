import json
import re

source = "retrieval_v2_target_sentences_v2.jsonl"

claims = {
    "1076": "James Jones missed the finals once.",
    "85895": "Garden State was shown at an American film fair.",
    "80075": "The Columbia River undergoes drainage."
}

gold = {
    "1076": {
        ("James_Jones_-LRB-basketball_player-RRB-", "15"),
        ("NBA_playoffs", "0")
    },
    "85895": {
        ("Garden_State_-LRB-film-RRB-", "6"),
        ("Sundance_Film_Festival", "0")
    },
    "80075": {
        ("Columbia_River", "4"),
        ("Drainage_basin", "0")
    }
}

stop = set("the a an is was were are has have once of in on at to and its it".split())

def tokens(text):
    return set(
        w for w in re.findall(r"[a-z0-9]+", text.lower())
        if w not in stop
    )

with open(source, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

for cid, claim in claims.items():
    ct = tokens(claim)
    page_groups = {}

    for row in rows:
        if row["claim_id"] != cid:
            continue

        st = tokens(row["sentence"])
        overlap = len(ct & st)
        precision = overlap / max(len(ct), 1)
        recall = overlap / max(len(st), 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-9)

        page_groups.setdefault(row["page_id"], []).append(
            (f1, row)
        )

    # Rank sentences inside each page, then take up to 2 per page.
    candidates = []
    for page_id, items in page_groups.items():
        items.sort(key=lambda x: x[0], reverse=True)
        candidates.extend(items[:2])

    candidates.sort(key=lambda x: x[0], reverse=True)

    print("\n" + "=" * 60)
    print("CLAIM:", claim)

    selected = candidates[:5]

    for rank, (score, row) in enumerate(selected, 1):
        is_gold = (row["page_id"], row["sentence_id"]) in gold[cid]
        print(
            f"\nRank {rank} | F1={score:.3f} | "
            f"GOLD={'YES' if is_gold else 'NO'}"
        )
        print(row["page_title"], "| sentence", row["sentence_id"])
        print(row["sentence"])

    print("\nGold in Top-5:", sum(
        (r["page_id"], r["sentence_id"]) in gold[cid]
        for _, r in selected
    ), "/2")

