import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

BRIDGES = {"by", "the", "of", "and", "de", "van", "von"}
ARTICLES = {"the", "a", "an"}

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def words(text):
    return re.findall(r"[A-Za-z0-9]+", text)

def normalize(text):
    result = [w.lower() for w in words(
        text.replace("-LRB-", " ").replace("-RRB-", " ")
    )]
    while result and result[0] in ARTICLES:
        result.pop(0)
    return result

def extract_subject(claim):
    text = claim.strip().rstrip(".?!")
    match = re.search(
        r"\b(?:is|are|was|were|has|have|does|do)\b",
        text,
        flags=re.IGNORECASE
    )
    if match:
        text = text[:match.start()]
    return text.strip()

def extract_entities(claim):
    subject = extract_subject(claim)
    subject = re.sub(r"^(the|a|an)\s+", "", subject, flags=re.I)
    entities = []

    # Subject is the primary entity candidate.
    if subject:
        entities.append(subject)

    # Additional multiword capitalized entities only.
    parts = words(claim)
    current = []

    for word in parts:
        if word[0].isupper():
            current.append(word)
        elif word.lower() in BRIDGES and current:
            current.append(word)
        else:
            if len(current) >= 2:
                entities.append(" ".join(current))
            current = []

    if len(current) >= 2:
        entities.append(" ".join(current))

    result = []
    for entity in entities:
        if entity and entity.lower() not in [x.lower() for x in result]:
            result.append(entity)

    return result

def strict_match(title, entity):
    title_words = normalize(title)
    entity_words = normalize(entity)

    if not entity_words or len(title_words) < len(entity_words):
        return False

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

conn.close()

print("\nEligible:", eligible)
print("Gold page coverage:", hits, "/", eligible)
print("Total candidates:", total_candidates)
print("Average candidates:", round(total_candidates / max(eligible, 1), 2))
print("Candidate coverage only; not Top-5 sentence recall.")
