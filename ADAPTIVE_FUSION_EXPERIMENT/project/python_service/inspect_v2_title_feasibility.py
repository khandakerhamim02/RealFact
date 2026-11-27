import json
from collections import Counter
from pathlib import Path
import app
import inspect

path = Path("fever_rank1_evaluation_300.jsonl")

records = [
    json.loads(line)
    for line in path.open("r", encoding="utf-8")
]

print("TOTAL RECORDS:", len(records))
print("GOLD LABEL DISTRIBUTION:", dict(Counter(x["gold_label"] for x in records)))
print("VERIFIABLE DISTRIBUTION:", dict(Counter(x["verifiable"] for x in records)))

print("\n========== SUBJECT EXTRACTION ==========")
print(inspect.getsource(app.extract_subject))
print(inspect.getsource(app.title_phrases))

print("\n========== FIRST 20 CLAIMS ==========")

for item in records[:20]:
    claim = item["claim"]
    phrases = app.title_phrases(claim)

    print("\nCLAIM:", claim)
    print("EXTRACTED TITLE PHRASES:", phrases)

print("\n========== SAMPLE COMPLETE ==========")
