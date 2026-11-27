import json
import re
import sqlite3
import time

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def raw_tokens(text):
    return re.findall(r"[^\W_]+", text.lower())

def extract_subject(claim):
    text = claim.strip().rstrip(".?!")
    match = re.search(
        r"\b(?:is|are|was|were|has|have|does|do)\b",
        text,
        flags=re.IGNORECASE
    )
    if match:
        text = text[:match.start()]
    return text.strip().lower()

def contains_phrase(title, phrase):
    title_tokens = raw_tokens(title)
    phrase_tokens = raw_tokens(phrase)

    if not phrase_tokens:
        return False

    n = len(phrase_tokens)
    return any(
        title_tokens[i:i+n] == phrase_tokens
        for i in range(len(title_tokens) - n + 1)
    )

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(r["id"]): r for r in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()

page_hits = 0
exact_hits = 0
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
                gold.add((str(ev[2]), str(ev[3])))

    if not gold:
        continue

    eligible += 1
    claim = item["claim"]
    subject = extract_subject(claim)
    query = '"' + subject.replace('"', '""') + '"'

    try:
        cur.execute("""
            SELECT DISTINCT page_title, page_id
            FROM evidence
            WHERE page_title MATCH ?
            LIMIT 5000
        """, (query,))

        candidates = [
            (title, pid)
            for title, pid in cur.fetchall()
            if contains_phrase(title, subject)
        ]

    except sqlite3.Error as e:
        print("ERROR:", cid, str(e))
        continue

    candidate_ids = {str(pid) for _, pid in candidates}
    hit_pages = {pid for pid, _ in gold} & candidate_ids

    if hit_pages:
        page_hits += 1

    if any(
        page_id in candidate_ids
        for page_id, sentence_id in gold
    ):
        exact_hits += 1

    print(
        f"ID {cid} | Subject={subject!r} | "
        f"Candidate pages={len(candidates)} | "
        f"Gold page={'YES' if hit_pages else 'NO'}"
    )

    if hit_pages:
        for title, pid in candidates:
            if str(pid) in hit_pages:
                print("  MATCH:", title, "|", pid)

conn.close()

print("\n" + "=" * 60)
print("Eligible claims:", eligible)
print("Gold page candidate coverage:", page_hits, "/", eligible)
print("Exact page availability:", exact_hits, "/", eligible)
print("Note: Candidate-page coverage only, not sentence recall.")
