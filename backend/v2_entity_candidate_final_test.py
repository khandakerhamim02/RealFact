import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

IGNORE = {
    "american", "russian", "japanese",
    "february", "june", "five", "first",
    "second", "third"
}
BRIDGES = {"by", "the", "of", "and", "de", "van", "von", "to", "a", "an"}

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def normalize(text):
    text = text.lower().replace("-lrb-", " ").replace("-rrb-", " ")
    return re.findall(r"[a-z0-9]+", text)

def extract_entities(claim):
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    entities, current = [], []

    for word in words:
        low = word.lower()

        if low in {"the", "a", "an"} and not current:
            continue

        if low in IGNORE:
            if current:
                entities.append(" ".join(current))
                current = []
            continue

        if word[0].isupper():
            current.append(word)
        elif low in BRIDGES and current:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    result = []
    for entity in entities:
        entity = entity.strip()
        if entity and entity.lower() not in [x.lower() for x in result]:
            result.append(entity)

    final = []
    for entity in result:
        contained = any(
            entity.lower() != other.lower()
            and re.search(
                r"(?<![A-Za-z0-9])" + re.escape(entity) + r"(?![A-Za-z0-9])",
                other,
                re.IGNORECASE
            )
            for other in result
        )
        if not contained:
            final.append(entity)

    return final

def strict_match(title, entity):
    title_words = normalize(title)
    entity_words = normalize(entity)

    while title_words and title_words[0] in {"the", "a", "an"}:
        title_words.pop(0)

    while entity_words and entity_words[0] in {"the", "a", "an"}:
        entity_words.pop(0)

    return bool(entity_words) and title_words[:len(entity_words)] == entity_words

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(x["id"]): x for x in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()

eligible = hits = total_candidates = 0

for item in pilot:
    cid = str(item["id"])
    original = source_by_id.get(cid)
    if not original:
        continue

    gold = {
        str(ev[2])
        for group in original.get("gold_evidence", [])
        for ev in group
        if len(ev) >= 4
    }

    if not gold:
        continue

    eligible += 1
    entities = extract_entities(item["claim"])
    candidates = {}

    for entity in entities:
        query = '"' + entity.replace('"', '""') + '"'

        try:
            cur.execute("""
                SELECT DISTINCT page_title, page_id
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 5000
            """, (query,))

            for title, pid in cur.fetchall():
                if strict_match(title, entity):
                    candidates[str(pid)] = title
        except sqlite3.Error:
            pass

    matched = gold.intersection(candidates.keys())
    total_candidates += len(candidates)

    if matched:
        hits += 1

    print(
        f"ID {cid} | Entities={entities} | "
        f"Candidates={len(candidates)} | "
        f"Gold={'YES' if matched else 'NO'}"
    )

    for pid in matched:
        print("  GOLD MATCH:", candidates[pid])

conn.close()

print("\nEligible claims:", eligible)
print("Gold page coverage:", hits, "/", eligible)
print("Total candidates:", total_candidates)
print("Average candidates:", round(total_candidates / max(eligible, 1), 2))
print("Candidate coverage only; not Top-5 sentence recall.")
