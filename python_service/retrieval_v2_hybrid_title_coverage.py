import json
import sqlite3
import app

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

results = []

db = sqlite3.connect(r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db")
db.row_factory = sqlite3.Row

for item in records:
    claim = item["claim"]
    phrases = app.title_phrases(claim)

    if not phrases:
        import re
        match = re.search(
            r"\b(?:is|are|was|were|has|have|does|do|did|had)\b",
            claim,
            re.I
        )
        if match:
            subject = claim[:match.start()].strip()
            subject = re.sub(r"^(the|a|an)\s+", "", subject, flags=re.I)
            subject = subject.strip(" ,.'\"")
            phrases = [subject] if subject else []

    found = []

    for phrase in phrases:
        if not phrase:
            continue

        rows = db.execute("""
            SELECT DISTINCT page_title
            FROM evidence
            WHERE page_title = ?
            LIMIT 5
        """, (phrase,)).fetchall()

        found.extend(row["page_title"] for row in rows)

    results.append({
        "id": item["id"],
        "claim": claim,
        "phrases": phrases,
        "matched_titles": found
    })

db.close()

matched = [x for x in results if x["matched_titles"]]
unmatched = [x for x in results if not x["matched_titles"]]

print("TOTAL:", len(results))
print("EXACT TITLE MATCH:", len(matched))
print("NO EXACT TITLE MATCH:", len(unmatched))
print("MATCH RATE:", round(len(matched) / len(results) * 100, 2), "%")

print("\n========== MATCHED EXAMPLES ==========")
for x in matched[:15]:
    print("\nCLAIM:", x["claim"])
    print("PHRASE:", x["phrases"])
    print("TITLE:", x["matched_titles"])

print("\n========== UNMATCHED EXAMPLES ==========")
for x in unmatched[:20]:
    print("\nCLAIM:", x["claim"])
    print("PHRASE:", x["phrases"])

with open("retrieval_v2_hybrid_title_coverage.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print("\nSaved: retrieval_v2_hybrid_title_coverage.json")
