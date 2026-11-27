import json
import re
import unicodedata
from pathlib import Path

CANDIDATE_FILE = Path(r"..\python_service\retrieval_v3_hybrid_candidate_generator_153.json")
GOLD_FILE = Path(r"..\python_service\retrieval_v2_spacy_gold_entity_evaluation.json")
OUTPUT_FILE = Path(r"..\python_service\retrieval_v3_hybrid_candidate_evaluation_153.json")

def normalize(value):
    value = str(value).replace("_", " ")
    replacements = {
        "-LRB-": "(", "-RRB-": ")",
        "-LSB-": "[", "-RSB-": "]",
        "-LCB-": "{", "-RCB-": "}"
    }
    for old, new in replacements.items():
        value = value.replace(old, new)

    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = value.casefold()
    return " ".join(re.findall(r"[a-z0-9]+", value))

candidates = json.loads(CANDIDATE_FILE.read_text(encoding="utf-8"))
gold_data = json.loads(GOLD_FILE.read_text(encoding="utf-8"))

candidate_map = {str(x["id"]): x for x in candidates}
results = []

for row in gold_data["results"]:
    gold_titles = row.get("gold_titles", [])
    if not gold_titles:
        continue

    generated = candidate_map.get(str(row["id"]), {})
    candidate_items = generated.get("candidates", [])

    phrases = [
        item if isinstance(item, str) else item["text"]
        for item in candidate_items
    ]

    exact_matches = []
    phrase_matches = []

    for candidate in phrases:
        candidate_norm = normalize(candidate)
        if not candidate_norm:
            continue

        for title in gold_titles:
            title_norm = normalize(title)

            if candidate_norm == title_norm:
                exact_matches.append({
                    "candidate": candidate,
                    "gold_title": title
                })
            elif candidate_norm in title_norm or title_norm in candidate_norm:
                phrase_matches.append({
                    "candidate": candidate,
                    "gold_title": title
                })

    matched = bool(exact_matches or phrase_matches)

    results.append({
        "id": row["id"],
        "claim": row["claim"],
        "candidates": phrases,
        "gold_titles": gold_titles,
        "exact_matches": exact_matches,
        "phrase_matches": phrase_matches,
        "matched": matched
    })

total = len(results)
exact_count = sum(bool(x["exact_matches"]) for x in results)
phrase_only_count = sum(
    bool(x["phrase_matches"]) and not bool(x["exact_matches"])
    for x in results
)
matched_count = sum(x["matched"] for x in results)

summary = {
    "total_input": len(candidates),
    "evaluated_gold_claims": total,
    "exact_match_claims": exact_count,
    "phrase_only_claims": phrase_only_count,
    "matched_claims": matched_count,
    "unmatched_claims": total - matched_count,
    "match_rate_percent": round(matched_count / total * 100, 2) if total else 0
}

output = {
    "method": "Reconstructed lexical matching: normalized exact or substring comparison",
    "summary": summary,
    "results": results
}

OUTPUT_FILE.write_text(
    json.dumps(output, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("\n========== HYBRID CANDIDATE EVALUATION ==========")
print(json.dumps(summary, indent=2))

print("\n--- UNMATCHED CLAIMS ---")
for row in results:
    if not row["matched"]:
        print(row["id"], "|", row["claim"])
        print("Gold:", row["gold_titles"])

print("\nSaved:", OUTPUT_FILE)
