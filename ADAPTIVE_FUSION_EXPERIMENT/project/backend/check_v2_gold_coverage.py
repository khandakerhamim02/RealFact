import json

source = r"retrieval_v2_target_sentences_v2.jsonl"

gold = {
    "1076": [
        ("James_Jones_-LRB-basketball_player-RRB-", "15"),
        ("NBA_playoffs", "0")
    ],
    "85895": [
        ("Garden_State_-LRB-film-RRB-", "6"),
        ("Sundance_Film_Festival", "0")
    ],
    "80075": [
        ("Columbia_River", "4"),
        ("Drainage_basin", "0")
    ]
}

with open(source, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

for claim_id, targets in gold.items():
    print(f"\nClaim {claim_id}")
    for page_id, sentence_id in targets:
        found = [
            r for r in rows
            if r["claim_id"] == claim_id
            and r["page_id"] == page_id
            and r["sentence_id"] == sentence_id
        ]
        print(f"{page_id} | sentence {sentence_id}:",
              "FOUND" if found else "MISSING")
        if found:
            print(" ", found[0]["sentence"])

