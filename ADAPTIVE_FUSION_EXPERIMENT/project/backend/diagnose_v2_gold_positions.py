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
    groups = {}

    for row in rows:
        if row["claim_id"] != cid:
            continue

        context = row["page_title"] + " " + row["sentence"]
        st = tokens(context)

        overlap = len(ct & st)
        p = overlap / max(len(ct), 1)
        r = overlap / max(len(st), 1)
        score = 2 * p * r / max(p + r, 1e-9)

        groups.setdefault(row["page_id"], []).append((score, row))

    print("\n" + "=" * 65)
    print("CLAIM:", claim)

    page_candidates = []

    for page_id, items in groups.items():
        items.sort(key=lambda x: x[0], reverse=True)

        for page_rank, (score, row) in enumerate(items, 1):
            is_gold = (row["page_id"], row["sentence_id"]) in gold[cid]

            if is_gold:
                print(
                    f"\nGOLD: {row['page_title']} | sentence {row['sentence_id']}"
                )
                print(f"Score: {score:.4f}")
                print(f"Position inside page: {page_rank}/{len(items)}")
                print(f"Selected by page top-2: {'YES' if page_rank <= 2 else 'NO'}")

        page_candidates.extend(items[:2])

    page_candidates.sort(key=lambda x: x[0], reverse=True)

    for rank, (score, row) in enumerate(page_candidates, 1):
        if (row["page_id"], row["sentence_id"]) in gold[cid]:
            print(f"Global rank after page top-2: {rank} | Score: {score:.4f}")

    selected = page_candidates[:5]
    found = sum(
        (row["page_id"], row["sentence_id"]) in gold[cid]
        for _, row in selected
    )

    print(f"\nGold evidence in final Top-5: {found}/2")

