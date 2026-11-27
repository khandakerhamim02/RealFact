import json
import re

PATH = "pilot_30_v3_results.jsonl"

VERBS = {
    "is", "are", "was", "were", "has", "have", "had",
    "does", "do", "did", "missed", "undergoes", "contains",
    "released", "publishes", "published", "makes", "made",
    "acted", "directed", "includes", "founded", "became",
    "reached", "won", "lost", "wrote", "stars", "starred"
}

def extract_subject(claim):
    words = claim.split()

    for i, word in enumerate(words):
        clean = re.sub(r"[^a-zA-Z]", "", word).lower()

        if clean in VERBS:
            return " ".join(words[:i]).strip()

    return "NOT DETECTED"

with open(PATH, encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

for item in records:
    claim = item["claim"]
    subject = extract_subject(claim)

    print(f"\nID: {item['id']}")
    print("Claim:  ", claim)
    print("Subject:", subject)

