import json
import re
from collections import Counter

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
        word for word in re.findall(r"[a-z0-9]+", text.lower())
        if word not in stop
    )

with open(source, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

for claim_id, claim in claims.items():
    claim_tokens = tokens(claim)
    ranked = []

    for row in rows:
        if row["claim_id"] != claim_id:
            continue

        sentence_tokens = tokens(row["sentence"])
        overlap = len(claim_tokens & sentence_tokens)
        precision = overlap / max(len(claim_tokens), 1)
        recall = overlap / max(len(sentence_tokens), 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-9)

        is_gold = (row["page_id"], row["sentence_id"]) in gold[claim_id]

        ranked.append((f1, overlap, is_gold, row))

    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)

    print(f"\n{'='*65}")
    print("CLAIM:", claim)
    print("TOP 5:")

    for rank, (score, overlap, is_gold, row) in enumerate(ranked[:5], 1):
        print(
            f"\nRank {rank} | F1={score:.3f} | "
            f"Overlap={overlap} | GOLD={'YES' if is_gold else 'NO'}"
        )
        print(row["page_title"], "| sentence", row["sentence_id"])
        print(row["sentence"])

    found = sum(item[2] for item in ranked[:5])
    print(f"\nGold evidence in Top-5: {found}/2")

