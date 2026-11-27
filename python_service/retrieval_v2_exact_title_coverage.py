import json
import app
from collections import Counter

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

matched = []
unmatched = []

with app.connect() as con:
    for item in records:
        claim = item["claim"]
        phrases = app.title_phrases(claim)

        found = []

        for phrase in phrases:
            rows = con.execute("""
                SELECT DISTINCT page_title
                FROM evidence
                WHERE page_title = ?
                LIMIT 5
            """, (phrase,)).fetchall()

            found.extend(row["page_title"] for row in rows)

        result = {
            "id": item["id"],
            "claim": claim,
            "phrases": phrases,
            "matched_titles": found
        }

        if found:
            matched.append(result)
        else:
            unmatched.append(result)

print("TOTAL CLAIMS:", len(records))
print("EXACT TITLE MATCH:", len(matched))
print("NO EXACT TITLE MATCH:", len(unmatched))
print("MATCH RATE:", round(len(matched) / len(records) * 100, 2), "%")

print("\n========== MATCHED EXAMPLES ==========")
for item in matched[:15]:
    print("\nCLAIM:", item["claim"])
    print("PHRASE:", item["phrases"])
    print("TITLE:", item["matched_titles"])

print("\n========== UNMATCHED EXAMPLES ==========")
for item in unmatched[:20]:
    print("\nCLAIM:", item["claim"])
    print("PHRASE:", item["phrases"])

with open("retrieval_v2_exact_title_coverage.json", "w", encoding="utf-8") as f:
    json.dump({
        "total": len(records),
        "matched": matched,
        "unmatched": unmatched
    }, f, indent=2, ensure_ascii=False)

print("\nSaved: retrieval_v2_exact_title_coverage.json")
