import json
import re

PATH = "pilot_30_v3_results.jsonl"

IGNORE = {
    "the", "a", "an", "five", "first", "second",
    "third", "american", "russian", "japanese",
    "february", "june"
}

BRIDGES = {"by", "the", "of", "and", "de", "van", "von", "to"}

def extract_entities(claim):
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    entities = []
    current = []

    for i, word in enumerate(words):
        lower = word.lower()

        if lower in BRIDGES and current:
            current.append(word)
            continue

        if word[0].isupper() and lower not in IGNORE:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    # Preserve meaningful single-word subject entities.
    if words:
        first = words[0]
        if first[0].isupper() and first.lower() not in IGNORE:
            if not any(first.lower() == e.lower() for e in entities):
                entities.append(first)

    result = []
    for entity in entities:
        entity = re.sub(r"^(The|A|An) ", "", entity).strip()
        if entity and entity.lower() not in [x.lower() for x in result]:
            result.append(entity)

    return result

with open(PATH, encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

for item in records:
    entities = extract_entities(item["claim"])
    print(f"\nID: {item['id']}")
    print("Claim:", item["claim"])
    print("Entities:", entities)

