import json
import spacy
from collections import Counter

path = r"..\python_service\retrieval_v2_spacy_subjects_153.json"

with open(path, encoding="utf-8") as f:
    rows = json.load(f)

nlp = spacy.load("en_core_web_sm")

label_counts = Counter()
total_chunks = 0
total_entities = 0

for row in rows:
    doc = nlp(row["claim"])
    chunks = [chunk.text for chunk in doc.noun_chunks]
    entities = [(ent.text, ent.label_) for ent in doc.ents]

    total_chunks += len(chunks)
    total_entities += len(entities)

    for _, label in entities:
        label_counts[label] += 1

print("Total claims:", len(rows))
print("Total noun chunks:", total_chunks)
print("Total named entities:", total_entities)
print("Entity label counts:", dict(label_counts))

print("\n--- First 10 claims ---")
for row in rows[:10]:
    doc = nlp(row["claim"])
    print("\nID:", row["id"])
    print("Claim:", row["claim"])
    print("Noun chunks:", [c.text for c in doc.noun_chunks])
    print("Entities:", [(e.text, e.label_) for e in doc.ents])
