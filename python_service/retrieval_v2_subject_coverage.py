import json
import app

records = [
    json.loads(line)
    for line in open("fever_rank1_evaluation_300.jsonl", encoding="utf-8")
]

empty = []
non_empty = []

for item in records:
    phrases = app.title_phrases(item["claim"])

    if not phrases:
        empty.append(item)
    else:
        non_empty.append(item)

print("TOTAL CLAIMS:", len(records))
print("EMPTY TITLE PHRASES:", len(empty))
print("NON-EMPTY TITLE PHRASES:", len(non_empty))
print("EMPTY RATE:", round(len(empty) / len(records) * 100, 2), "%")

print("\n========== EMPTY EXAMPLES ==========")

for item in empty[:25]:
    print("\nID:", item["id"])
    print("CLAIM:", item["claim"])

