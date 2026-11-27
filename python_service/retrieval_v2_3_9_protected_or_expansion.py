import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
V1_FILE = Path("fever_rank1_evaluation_300.jsonl")
GOLD_FILE = Path("retrieval_v2_3_2_exact_page_id_audit.json")
MISSED_FILE = Path("retrieval_v2_3_missed_claims.json")
OUTPUT_FILE = Path("retrieval_v2_3_9_protected_or_expansion.json")

PER_QUERY_LIMIT = 1000

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "being", "in", "on", "at", "to", "of", "for", "from", "by",
    "with", "and", "or", "but", "as", "it", "its", "this", "that",
    "these", "those", "do", "does", "did", "has", "have", "had",
    "can", "could", "will", "would", "should", "located"
}

def tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    raw = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return list(dict.fromkeys(
        t for t in raw if len(t) > 1 and t not in STOPWORDS
    ))[:30]

def load_v1():
    records = {}
    with V1_FILE.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            records[str(item["id"])] = item
    return records

def load_records(path, key):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return data[key]

def gold_pairs(audit_record):
    pairs = set()
    for match in audit_record.get("matches", []):
        page_id = str(match["page_id"])
        for check in match.get("sentence_checks", []):
            if check.get("found"):
                pairs.add((page_id, str(check["sentence_id"])))
    return pairs

def main():
    v1_records = load_v1()
    gold_records = load_records(GOLD_FILE, "results")
    missed_records = load_records(MISSED_FILE, "claims")

    gold_by_id = {
        str(item["claim_id"]): item for item in gold_records
    }

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row

    claim_results = []

    try:
        for claim_item in missed_records:
            cid = str(claim_item["id"])

            if cid not in v1_records or cid not in gold_by_id:
                print("SKIPPED missing input:", cid)
                continue

            v1_item = v1_records[cid]
            v1_evidence = v1_item.get("api_response", {}).get("evidence", [])[:5]

            protected = []
            protected_keys = set()

            for ev in v1_evidence:
                key = (str(ev.get("page_id", "")), str(ev.get("sentence_id", "")))
                if key not in protected_keys:
                    protected.append(ev)
                    protected_keys.add(key)

            additions = {}

            claim_tokens = tokens(claim_item["claim"])

            for candidate in claim_item.get("candidates", []):
                phrase = candidate.get("text", "").strip()
                phrase_terms = tokens(phrase)
                context_terms = [
                    t for t in claim_tokens if t not in set(phrase_terms)
                ]

                if not phrase_terms or not context_terms:
                    continue

                title_query = (
                    'page_title : "' + phrase.replace('"', '""') + '"'
                )
                context_query = " OR ".join(
                    '"' + t.replace('"', '""') + '"'
                    for t in context_terms
                )

                try:
                    rows = con.execute("""
                        SELECT page_title, page_id, sentence_id, sentence,
                               bm25(evidence, 5.0, 1.0) AS score
                        FROM evidence
                        WHERE page_title MATCH ?
                           OR evidence MATCH ?
                        ORDER BY score
                        LIMIT ?
                    """, (title_query, context_query, PER_QUERY_LIMIT)).fetchall()

                except sqlite3.OperationalError as exc:
                    print("QUERY ERROR:", cid, phrase, str(exc))
                    continue

                for row in rows:
                    key = (str(row["page_id"]), str(row["sentence_id"]))

                    if key in protected_keys:
                        continue

                    score = float(row["score"])
                    old = additions.get(key)

                    if old is None or score < old["bm25_score"]:
                        additions[key] = {
                            "page_title": row["page_title"],
                            "page_id": key[0],
                            "sentence_id": key[1],
                            "evidence": row["sentence"],
                            "bm25_score": score,
                            "candidate_source": phrase
                        }

            ranked_additions = sorted(
                additions.values(),
                key=lambda x: x["bm25_score"]
            )

            combined = protected + ranked_additions
            gold = gold_pairs(gold_by_id[cid])

            def gold_hits(k):
                return sum(
                    (str(x.get("page_id", "")), str(x.get("sentence_id", ""))) in gold
                    for x in combined[:k]
                )

            def claim_hit(k):
                return any(
                    (str(x.get("page_id", "")), str(x.get("sentence_id", ""))) in gold
                    for x in combined[:k]
                )

            result = {
                "id": claim_item["id"],
                "claim": claim_item["claim"],
                "gold_sentence_count": len(gold),
                "v1_top5": protected,
                "v1_top5_preserved": True,
                "unique_additions": len(ranked_additions),
                "combined_evidence_count": len(combined),
                "hit_at_5": claim_hit(5),
                "hit_at_10": claim_hit(10),
                "hit_at_20": claim_hit(20),
                "hit_at_50": claim_hit(50),
                "gold_sentence_hits_at_10": gold_hits(10),
                "gold_sentence_hits_at_20": gold_hits(20),
                "gold_sentence_hits_at_50": gold_hits(50),
                "top50": combined[:50]
            }

            claim_results.append(result)

            print(
                "ID:", cid,
                "| V1 Top5:", claim_hit(5),
                "| Top10:", claim_hit(10),
                "| Top20:", claim_hit(20),
                "| Top50:", claim_hit(50),
                "| Additions:", len(ranked_additions)
            )

    finally:
        con.close()

    total = len(claim_results)

    summary = {
        "method": "Protected V1 Top5 + OR candidate expansion",
        "claims": total,
        "per_candidate_query_limit": PER_QUERY_LIMIT,
        "v1_top5_preserved_all": all(
            x["v1_top5_preserved"] for x in claim_results
        ),
        "v1_hit_at_5": sum(x["hit_at_5"] for x in claim_results),
        "protected_or_hit_at_10": sum(x["hit_at_10"] for x in claim_results),
        "protected_or_hit_at_20": sum(x["hit_at_20"] for x in claim_results),
        "protected_or_hit_at_50": sum(x["hit_at_50"] for x in claim_results),
        "average_unique_additions": (
            round(sum(x["unique_additions"] for x in claim_results) / total, 2)
            if total else 0
        )
    }

    output = {
        "summary": summary,
        "claims": claim_results
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.9 PROTECTED OR EXPANSION ==========")
    print(json.dumps(summary, indent=2))
    print("\nSaved:", OUTPUT_FILE)

if __name__ == "__main__":
    main()
