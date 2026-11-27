import json
import re
import unicodedata
from pathlib import Path

OLD_FILE = Path(r"..\python_service\retrieval_v2_candidate_generator_test.json")
GOLD_FILE = Path(r"..\python_service\retrieval_v2_spacy_gold_entity_evaluation.json")
OUTPUT_FILE = Path(r"..\python_service\retrieval_v2_old_candidates_fair_evaluation.json")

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

old_data = json.loads(OLD_FILE.read_text(encoding="utf-8"))
gold_data = json.loads(GOLD_FILE.read_text(encoding="utf-8"))

old_map = {str(x["id"]): x for x in old_data}
results = []

for row in gold_data["results"]:
    gold_titles = row.get("gold_titles", [])
    if not gold_titles:
        continue

    old_row = old_map.get(str(row["id"]), {})
    raw_candidates = old_row.get("candidates", [])

    phrases = [
        x["text"] if isinstance(x, dict) else str(x)
        for x in raw_candidates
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

    results.append({
        "id": row["id"],
        "claim": row["claim"],
        "candidates": phrases,
        "gold_titles": gold_titles,
        "exact_matches": exact_matches,
        "phrase_matches": phrase_matches,
        "matched": bool(exact_matches or phrase_matches)
    })

total = len(results)
exact_count = sum(bool(x["exact_matches"]) for x in results)
phrase_only = sum(
    bool(x["phrase_matches"]) and not bool(x["exact_matches"])
    for x in results
)
matched = sum(x["matched"] for x in results)

summary = {
    "evaluated_gold_claims": total,
    "exact_match_claims": exact_count,
    "phrase_only_claims": phrase_only,
    "matched_claims": matched,
    "unmatched_claims": total - matched,
    "match_rate_percent": round(matched / total * 100, 2) if total else 0
}

OUTPUT_FILE.write_text(
    json.dumps({"summary": summary, "results": results},
               ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("========== OLD CANDIDATE FAIR EVALUATION ==========")
print(json.dumps(summary, indent=2))
print("Saved:", OUTPUT_FILE)
