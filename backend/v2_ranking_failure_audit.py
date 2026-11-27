import json
import re
import sqlite3

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
SOURCE = r"..\python_service\fever_rank1_evaluation_300.jsonl"
TARGETS = {"85895", "124215"}

STOP = {"the", "a", "an", "is", "are", "was", "were", "has",
        "have", "had", "of", "in", "on", "at", "to", "for",
        "and", "or", "by", "with", "from", "as", "once"}
IGNORE = {"american", "russian", "japanese", "february", "june",
          "five", "first", "second", "third"}
BRIDGES = {"by", "the", "of", "and", "de", "van", "von", "to", "a", "an"}

def normalize(text):
    text = text.lower().replace("-lrb-", " ").replace("-rrb-", " ")
    return re.findall(r"[a-z0-9]+", text)

def entities(claim):
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", claim)
    result, current = [], []

    for word in words:
        low = word.lower()
        if low in {"the", "a", "an"} and not current:
            continue
        if low in IGNORE:
            if current:
                result.append(" ".join(current))
                current = []
            continue
        if word[0].isupper():
            current.append(word)
        elif low in BRIDGES and current:
            current.append(word)
        else:
            if current:
                result.append(" ".join(current))
                current = []

    if current:
        result.append(" ".join(current))

    final = []
    for entity in result:
        if entity and entity.lower() not in [x.lower() for x in final]:
            final.append(entity)

    return [
        e for e in final
        if not any(
            e.lower() != other.lower()
            and re.search(r"(?<![A-Za-z0-9])" + re.escape(e) +
                          r"(?![A-Za-z0-9])", other, re.I)
            for other in final
        )
    ]

def strict_match(title, entity):
    a, b = normalize(title), normalize(entity)
    while a and a[0] in {"the", "a", "an"}:
        a.pop(0)
    while b and b[0] in {"the", "a", "an"}:
        b.pop(0)
    return bool(b) and a[:len(b)] == b

def terms(text):
    return {w for w in normalize(text) if len(w) > 1 and w not in STOP}

with open(SOURCE, encoding="utf-8") as f:
    source = {
        str(x["id"]): x
        for x in (json.loads(line) for line in f if line.strip())
    }

conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.row_factory = sqlite3.Row

for cid in sorted(TARGETS):
    item = source[cid]
    claim = item["claim"]
    claim_terms = terms(claim)

    print("\n" + "=" * 75)
    print("ID:", cid, "| CLAIM:", claim)
    print("ENTITIES:", entities(claim))

    gold = set()
    for group in item.get("gold_evidence", []):
        for ev in group:
            if len(ev) >= 4:
                gold.add((str(ev[2]), str(ev[3])))

    print("\nGOLD EVIDENCE:")
    for pid, sid in sorted(gold):
        cur.execute("""
            SELECT page_title, sentence
            FROM evidence
            WHERE page_title MATCH ?
              AND page_id = ?
              AND sentence_id = ?
            LIMIT 1
        """, ('"' + " ".join(normalize(pid.replace("_", " "))) + '"',
              pid, sid))
        row = cur.fetchone()
        print("  ", pid, "| sentence", sid)
        if row:
            print("    ", row["sentence"])
        else:
            print("     Exact sentence lookup not found by this title query.")

    pages = {}
    for entity in entities(claim):
        query = '"' + entity.replace('"', '""') + '"'
        try:
            cur.execute("""
                SELECT DISTINCT page_title, page_id
                FROM evidence
                WHERE page_title MATCH ?
                LIMIT 5000
            """, (query,))
            for row in cur.fetchall():
                if strict_match(row["page_title"], entity):
                    pages[str(row["page_id"])] = (row["page_title"], query)
        except sqlite3.Error:
            pass

    ranked_pages = sorted(
        pages.items(),
        key=lambda p: (
            len(claim_terms & terms(p[1][0])),
            -len(terms(p[1][0]))
        ),
        reverse=True
    )[:30]

    evidence = {}
    for pid, (title, query) in ranked_pages:
        cur.execute("""
            SELECT page_title, page_id, sentence_id, sentence
            FROM evidence
            WHERE page_title MATCH ? AND page_id = ?
            LIMIT 1000
        """, (query, pid))

        for row in cur.fetchall():
            key = (str(row["page_id"]), str(row["sentence_id"]))
            evidence[key] = (row["page_title"], row["sentence"])

    ranked = []
    for key, (title, sentence) in evidence.items():
        combined = terms(title + " " + sentence)
        score = len(claim_terms & combined) / max(len(claim_terms), 1)
        ranked.append((score, key, title, sentence))

    ranked.sort(key=lambda x: x[0], reverse=True)

    print("\nTOP 10 V2 SENTENCES:")
    for rank, (score, key, title, sentence) in enumerate(ranked[:10], 1):
        marker = " **GOLD**" if key in gold else ""
        print(f"{rank}. score={score:.3f} | {title} | page={key[0]} | sentence={key[1]}{marker}")
        print("   ", sentence)

conn.close()
