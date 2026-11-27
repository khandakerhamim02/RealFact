import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
LIMIT = 10000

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

def main():
    missed = json.loads(
        Path("retrieval_v2_3_missed_claims.json").read_text(encoding="utf-8")
    )["claims"]

    audit = json.loads(
        Path("retrieval_v2_3_6_1_bm25_rank_audit.json").read_text(encoding="utf-8")
    )["results"]

    claims = {str(x["id"]): x for x in missed}
    failed = [x for x in audit if x.get("status") == "NOT_IN_TOP_10000"]

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row
    results = []

    try:
        for item in failed:
            claim = claims[str(item["claim_id"])]["claim"]
            phrase = item["candidate"]
            page_id = str(item["gold_page_id"])
            sid = str(item["gold_sentence_id"])

            phrase_terms = tokens(phrase)
            claim_terms = tokens(claim)
            context_terms = [
                t for t in claim_terms if t not in set(phrase_terms)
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
                    SELECT page_id, sentence_id,
                           bm25(evidence, 5.0, 1.0) AS score
                    FROM evidence
                    WHERE page_title MATCH ?
                       OR evidence MATCH ?
                    ORDER BY score
                    LIMIT ?
                """, (title_query, context_query, LIMIT)).fetchall()

                target_rank = next(
                    (
                        i for i, row in enumerate(rows, 1)
                        if str(row["page_id"]) == page_id
                        and str(row["sentence_id"]) == sid
                    ),
                    None
                )

                results.append({
                    "claim_id": item["claim_id"],
                    "candidate": phrase,
                    "gold_title": item["gold_title"],
                    "gold_page_id": page_id,
                    "gold_sentence_id": sid,
                    "returned_rows": len(rows),
                    "or_rank": target_rank,
                    "hit_at_100": target_rank is not None and target_rank <= 100,
                    "hit_at_1000": target_rank is not None and target_rank <= 1000,
                    "hit_at_10000": target_rank is not None,
                    "status": "FOUND" if target_rank else "NOT_FOUND"
                })

            except sqlite3.OperationalError as exc:
                results.append({
                    "claim_id": item["claim_id"],
                    "candidate": phrase,
                    "error": str(exc)
                })

    finally:
        con.close()

    valid = [x for x in results if "status" in x]

    output = {
        "method": "OR expansion: title MATCH OR evidence MATCH",
        "search_limit": LIMIT,
        "tests": len(valid),
        "hit_at_100": sum(x["hit_at_100"] for x in valid),
        "hit_at_1000": sum(x["hit_at_1000"] for x in valid),
        "hit_at_10000": sum(x["hit_at_10000"] for x in valid),
        "not_found": sum(x["status"] == "NOT_FOUND" for x in valid),
        "results": results
    }

    Path("retrieval_v2_3_8_or_expansion_audit.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.8 OR EXPANSION AUDIT ==========")
    print(json.dumps({
        k: v for k, v in output.items() if k != "results"
    }, indent=2))

    for x in valid:
        print(
            "ID:", x["claim_id"],
            "| Candidate:", x["candidate"],
            "| OR Rank:", x["or_rank"]
        )

    print("\nSaved: retrieval_v2_3_8_or_expansion_audit.json")

if __name__ == "__main__":
    main()

