import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

STOP = {"the", "a", "an", "is", "are", "was", "were", "has",
        "have", "had", "of", "in", "on", "at", "to", "for",
        "and", "or", "by", "with", "from", "as"}

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def tok(text):
    return re.findall(r"[^\W_]+", text.lower())

def contains_phrase(title, phrase):
    a, b = tok(title), phrase.split()
    return any(a[i:i+len(b)] == b for i in range(len(a)-len(b)+1))

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(x["id"]): x for x in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()

page_hits = 0
eligible = 0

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
    words = [w for w in tok(item["claim"]) if w not in STOP and len(w) > 1]

    phrases = []
    for n in range(5, 1, -1):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i:i+n])
            if phrase not in phrases:
                phrases.append(phrase)

    candidates = {}

    for phrase in phrases:
        query = '"' + phrase.replace('"', '""') + '"'
        try:
            cur.execute("""
                SELECT DISTINCT page_title, page_id
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 500
            """, (query,))

            for title, pid in cur.fetchall():
                if contains_phrase(title, phrase):
                    candidates[str(pid)] = title

        except sqlite3.Error:
            continue

    hits = gold.intersection(candidates.keys())

    if hits:
        page_hits += 1

    print(
        f"ID {cid} | phrases={len(phrases)} | "
        f"candidate pages={len(candidates)} | "
        f"Gold page={'YES' if hits else 'NO'}"
    )

    for pid in hits:
        print("  GOLD MATCH:", candidates[pid], "|", pid)

conn.close()

print("\nEligible claims:", eligible)
print("Gold page candidate coverage:", page_hits, "/", eligible)
print("This is candidate-page coverage, not Top-5 sentence recall.")
