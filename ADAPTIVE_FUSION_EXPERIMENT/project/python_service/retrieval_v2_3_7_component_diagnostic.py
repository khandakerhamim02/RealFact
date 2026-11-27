import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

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

def matched(con, sql, params):
    return con.execute(sql, params).fetchone() is not None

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

            params = (page_id, sid)

            try:
                title_ok = matched(con, """
                    SELECT 1 FROM evidence
                    WHERE page_title MATCH ?
                      AND page_id = ? AND sentence_id = ?
                    LIMIT 1
                """, (title_query, page_id, sid))

                context_ok = matched(con, """
                    SELECT 1 FROM evidence
                    WHERE evidence MATCH ?
                      AND page_id = ? AND sentence_id = ?
                    LIMIT 1
                """, (context_query, page_id, sid))

                combined_ok = matched(con, """
                    SELECT 1 FROM evidence
                    WHERE page_title MATCH ?
                      AND evidence MATCH ?
                      AND page_id = ? AND sentence_id = ?
                    LIMIT 1
                """, (title_query, context_query, page_id, sid))

                if title_ok and context_ok and combined_ok:
                    reason = "BOTH_COMPONENTS_MATCH"
                elif title_ok and not context_ok:
                    reason = "CONTEXT_TERM_MISMATCH"
                elif context_ok and not title_ok:
                    reason = "TITLE_PHRASE_MISMATCH"
                else:
                    reason = "BOTH_COMPONENTS_MISMATCH"

                results.append({
                    "claim_id": item["claim_id"],
                    "candidate": phrase,
                    "gold_title": item["gold_title"],
                    "gold_sentence_id": sid,
                    "title_match": title_ok,
                    "context_match": context_ok,
                    "combined_match": combined_ok,
                    "reason": reason
                })

            except sqlite3.OperationalError as exc:
                results.append({
                    "claim_id": item["claim_id"],
                    "candidate": phrase,
                    "error": str(exc)
                })

    finally:
        con.close()

    valid = [x for x in results if "reason" in x]
    counts = {}
    for x in valid:
        counts[x["reason"]] = counts.get(x["reason"], 0) + 1

    output = {
        "method": "Exact Gold sentence component diagnosis",
        "failed_tests_checked": len(valid),
        "reason_counts": counts,
        "results": results
    }

    Path("retrieval_v2_3_7_component_diagnostic.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.7 COMPONENT DIAGNOSTIC ==========")
    print(json.dumps({
        "failed_tests_checked": len(valid),
        "reason_counts": counts
    }, indent=2))

    print("\nSample results:")
    for x in valid[:15]:
        print(
            "ID:", x["claim_id"],
            "| Candidate:", x["candidate"],
            "| Title:", x["title_match"],
            "| Context:", x["context_match"],
            "| Reason:", x["reason"]
        )

    print("\nSaved: retrieval_v2_3_7_component_diagnostic.json")

if __name__ == "__main__":
    main()
