import json
import spacy
from pathlib import Path

INPUT = Path(r"..\python_service\retrieval_v2_spacy_subjects_153.json")
OUTPUT = Path(r"..\python_service\retrieval_v3_spacy_candidate_generator_153.json")

nlp = spacy.load("en_core_web_sm")

ALLOWED_ENTITY_LABELS = {
    "PERSON", "ORG", "GPE", "FAC", "WORK_OF_ART",
    "PRODUCT", "EVENT", "NORP", "LOC"
}

rows = json.loads(INPUT.read_text(encoding="utf-8"))
results = []

for row in rows:
    doc = nlp(row["claim"])
    candidates = []
    sources = {}

    date_entities = [
        ent.text.casefold()
        for ent in doc.ents
        if ent.label_ in {"DATE", "TIME"}
    ]

    def add_candidate(text, source):
        text = " ".join(text.split()).strip()
        if not text:
            return

        key = text.casefold()
        if key not in sources:
            candidates.append(text)
            sources[key] = []

        if source not in sources[key]:
            sources[key].append(source)

    for chunk in doc.noun_chunks:
        phrase = chunk.text.strip()

        if any(
            phrase.casefold() in date_text
            for date_text in date_entities
        ):
            continue

        add_candidate(phrase, "noun_chunk")

    for ent in doc.ents:
        if ent.label_ in ALLOWED_ENTITY_LABELS:
            add_candidate(ent.text, "entity_" + ent.label_)

    results.append({
        "id": row["id"],
        "claim": row["claim"],
        "candidates": candidates,
        "candidate_sources": sources
    })

OUTPUT.write_text(
    json.dumps(results, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("Total claims:", len(results))
print("Total candidates:", sum(len(x["candidates"]) for x in results))
print("Claims with candidates:", sum(bool(x["candidates"]) for x in results))
print("Saved:", OUTPUT)

print("\nFirst 5 records:")
for row in results[:5]:
    print("\nID:", row["id"])
    print("Claim:", row["claim"])
    print("Candidates:", row["candidates"])
