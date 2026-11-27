import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

BRIDGES = {"by", "the", "of", "and", "de", "van", "von"}

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def words(text):
    return re.findall(r"[A-Za-z0-9]+", text)

def extract_entities(claim):
    parts = re.findall(r"[A-Za-z0-9]+", claim)
    entities = []
    current = []

    for i, word in enumerate(parts):
        capitalized = word[0].isupper()

        if capitalized:
            current.append(word)
        elif word.lower() in BRIDGES and current:
            current.append(word)
        else:
            if current:
                entities.append(" ".join(current))
                current = []

    if current:
        entities.append(" ".join(current))

    cleaned = []
    for entity in entities:
        entity = re.sub(r"^(The|A|An) ", "", entity).strip()
        if entity and entity not in cleaned:
            cleaned.append(entity)

    return cleaned

def contains_phrase(title, phrase):
    a = [x.lower() for x in words(title)]
    b = [x.lower() for x in words(phrase)]
    return bool(b) and any(
        a[i:i+len(b)] == b
        for i in range(len(a)-len(b)+1)
    )

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(x["id"]): x for x in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()

eligible = 0
hits = 0

for item in pilot:
    cid = str(item["id"])
    original = source_by_id.get(cid)
    if not original:
        continue

    gold = set()
    for group in original.get("gold_evidence", []):
        for ev in group:
            if len(ev) >= 4:
                gold.add(str(ev[2]))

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
                if contains_phrase(title, entity):
                    candidates[str(pid)] = title

        except sqlite3.Error:
            pass

    matched = gold.intersection(candidates.keys())

    if matched:
        hits += 1

    print(
        f"ID {cid} | Entities={entities} | "
        f"Candidates={len(candidates)} | "
        f"Gold={'YES' if matched else 'NO'}"
    )

    for pid in matched:
        print("  MATCH:", candidates[pid], "|", pid)

conn.close()

print("\nEligible claims:", eligible)
print("Gold page candidate coverage:", hits, "/", eligible)
print("Candidate coverage only; not Top-5 retrieval recall.")
