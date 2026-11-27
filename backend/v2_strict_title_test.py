import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

STOP = {"the", "a", "an"}
BRIDGES = {"by", "the", "of", "and", "de", "van", "von"}

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def normalize(text):
    text = text.lower().replace("-lrb-", " ").replace("-rrb-", " ")
    return re.findall(r"[a-z0-9]+", text)

def extract_entities(claim):
    parts = re.findall(r"[A-Za-z0-9]+", claim)
    entities, current = [], []

    for word in parts:
        if word.lower() in STOP and not current:
            continue
        if word[0].isupper():
            current.append(word)
        elif word.lower() in BRIDGES and current:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    result = []
    for entity in entities:
        entity = re.sub(r"^(The|A|An) ", "", entity).strip()
        if entity and entity not in result:
            result.append(entity)
    return result

def strict_title_match(title, entity):
    title_words = normalize(title)
    entity_words = normalize(entity)

    if not entity_words or len(title_words) < len(entity_words):
        return False

    # Exact title or title followed by disambiguation words
    return title_words[:len(entity_words)] == entity_words

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(x["id"]): x for x in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()

eligible = 0
hits = 0
total_candidates = 0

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
                if strict_title_match(title, entity):
                    candidates[str(pid)] = title
        except sqlite3.Error:
            pass

    total_candidates += len(candidates)
    matched = gold.intersection(candidates.keys())

    if matched:
        hits += 1

    print(
        f"ID {cid} | Entities={entities} | "
        f"Candidates={len(candidates)} | "
        f"Gold={'YES' if matched else 'NO'}"
    )

conn.close()

print("\nEligible:", eligible)
print("Gold page coverage:", hits, "/", eligible)
print("Total candidates:", total_candidates)
print("Average candidates:", round(total_candidates / max(eligible, 1), 2))
print("Candidate coverage only; not Top-5 sentence recall.")
