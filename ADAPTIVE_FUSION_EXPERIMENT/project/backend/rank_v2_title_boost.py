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
    ranked = []

    for row in rows:
        if row["claim_id"] != cid:
            continue

        st = tokens(row["sentence"])
        pt = tokens(row["page_title"])

        sentence_overlap = len(ct & st)
        title_overlap = len(ct & pt)

        # Experimental lexical score, not a calibrated relevance probability.
        score = (sentence_overlap * 1.0) + (title_overlap * 1.5)

        is_gold = (row["page_id"], row["sentence_id"]) in gold[cid]
        ranked.append((score, is_gold, row))

    ranked.sort(key=lambda x: x[0], reverse=True)

    print("\n" + "=" * 60)
    print("CLAIM:", claim)

    for rank, (score, is_gold, row) in enumerate(ranked[:5], 1):
        print(
            f"\nRank {rank} | Score={score:.2f} | "
            f"GOLD={'YES' if is_gold else 'NO'}"
        )
        print(row["page_title"], "| sentence", row["sentence_id"])
        print(row["sentence"])

    print("\nGold in Top-5:", sum(x[1] for x in ranked[:5]), "/2")

