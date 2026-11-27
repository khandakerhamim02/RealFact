import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
PILOT = "pilot_30_v3_results.jsonl"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"

STOP = {
    "the", "a", "an", "is", "are", "was", "were", "has",
    "have", "had", "of", "in", "on", "at", "to", "for",
    "and", "or", "by", "with", "from", "as", "once"
}
IGNORE = {
    "american", "russian", "japanese", "february", "june",
    "five", "first", "second", "third"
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
    a = normalize(title)
    b = normalize(entity)

    while a and a[0] in {"the", "a", "an"}:
        a.pop(0)
    while b and b[0] in {"the", "a", "an"}:
        b.pop(0)

    return bool(b) and a[:len(b)] == b

def terms(text):
    return {
        w for w in normalize(text)
        if len(w) > 1 and w not in STOP
    }

def overlap_score(claim_terms, title, sentence):
    combined = terms(title + " " + sentence)
    if not claim_terms:
        return 0.0
    return len(claim_terms & combined) / len(claim_terms)

pilot = load(PILOT)
source = load(SOURCE)
source_by_id = {str(x["id"]): x for x in source}

conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.row_factory = sqlite3.Row

eligible = 0
page_covered = 0
top5_sentence_hits = 0
total_evidence = 0

for item in pilot:
    cid = str(item["id"])
    original = source_by_id.get(cid)
    if not original:
        continue

    gold = {
        (str(ev[2]), str(ev[3]))
        for group in original.get("gold_evidence", [])
        for ev in group
        if len(ev) >= 4
    }

    if not gold:
        continue

    eligible += 1
    claim = item["claim"]
    entities = extract_entities(claim)
    page_candidates = {}

    # Candidate discovery uses claim entities only, never gold IDs.
    for entity in entities:
        query = '"' + entity.replace('"', '""') + '"'
        try:
            cur.execute("""
                SELECT DISTINCT page_title, page_id
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 5000
            """, (query,))

            for row in cur.fetchall():
                title, pid = row["page_title"], str(row["page_id"])
                if strict_match(title, entity):
                    page_candidates[pid] = {
                        "title": title,
                        "query": query
                    }
        except sqlite3.Error:
            pass

    gold_page_ids = {pid for pid, _ in gold}
    if gold_page_ids.intersection(page_candidates):
        page_covered += 1

    claim_terms = terms(claim)

    # Rank candidate pages using lexical overlap with claim.
    ranked_pages = sorted(
        page_candidates.items(),
        key=lambda pair: (
            len(claim_terms & terms(pair[1]["title"])),
            -len(terms(pair[1]["title"]))
        ),
        reverse=True
    )[:30]

    evidence_rows = {}

    # Fetch sentences only from the 30 highest-ranked candidate pages.
    for pid, info in ranked_pages:
        try:
            cur.execute("""
                SELECT page_title, page_id, sentence_id, sentence
                FROM evidence
                WHERE page_title MATCH ? AND page_id = ?
                LIMIT 1000
            """, (info["query"], pid))

            for row in cur.fetchall():
                key = (str(row["page_id"]), str(row["sentence_id"]))
                evidence_rows[key] = {
                    "title": row["page_title"],
                    "sentence": row["sentence"]
                }
        except sqlite3.Error:
            pass

    ranked_sentences = []
    for key, row in evidence_rows.items():
        score = overlap_score(
            claim_terms,
            row["title"],
            row["sentence"]
        )
        ranked_sentences.append((score, key, row))

    ranked_sentences.sort(key=lambda x: x[0], reverse=True)
    top5 = ranked_sentences[:5]
    total_evidence += len(evidence_rows)

    hit = any(key in gold for _, key, _ in top5)
    if hit:
        top5_sentence_hits += 1

    print(
        f"ID {cid} | pages={len(page_candidates)} | "
        f"sentences={len(evidence_rows)} | "
        f"Gold page={'YES' if gold_page_ids.intersection(page_candidates) else 'NO'} | "
        f"Exact gold sentence Top5={'YES' if hit else 'NO'}"
    )

    for rank, (score, key, row) in enumerate(top5, 1):
        marker = " **GOLD**" if key in gold else ""
        print(
            f"  {rank}. score={score:.3f} | "
            f"{row['title']} | sentence={key[1]}{marker}"
        )

conn.close()

print("\n========== V2 TOP-5 EVALUATION ==========")
print("Eligible claims:", eligible)
print("Gold page candidate coverage:", page_covered, "/", eligible)
print("Exact gold sentence Top-5 coverage:", top5_sentence_hits, "/", eligible)
print("Total retrieved candidate sentences:", total_evidence)
print("Ranking: lexical overlap of claim with page title + sentence")
print("This is a prototype evaluation, not a full-dataset recall estimate.")
