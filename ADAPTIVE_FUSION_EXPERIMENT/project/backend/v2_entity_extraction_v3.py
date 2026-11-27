import json
import re

PATH = "pilot_30_v3_results.jsonl"

BRIDGES = {"by", "the", "of", "and", "de", "van", "von", "to"}
IGNORE = {"a", "an", "the", "five", "first", "second", "third"}

def extract_entities(claim):
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    entities = []
    current = []

    for word in words:
        lower = word.lower()

        if lower in IGNORE and not current:
            continue

        if word[0].isupper():
            current.append(word)
        elif lower in BRIDGES and current:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    # Remove entities that are contained inside a longer extracted entity.
    normalized = []
    for entity in entities:
        entity = entity.strip()
        if entity and entity.lower() not in [x.lower() for x in normalized]:
            normalized.append(entity)

    final = []
    for entity in normalized:
        contained = any(
            entity.lower() != other.lower()
            and re.search(
                r"(?<![A-Za-z0-9])" + re.escape(entity) + r"(?![A-Za-z0-9])",
                other,
                re.IGNORECASE
            )
            for other in normalized
        )
        if not contained:
            final.append(entity)

    return final

with open(PATH, encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

for item in records:
    print(f"\nID: {item['id']}")
    print("Claim:", item["claim"])
    print("Entities:", extract_entities(item["claim"]))
