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
        Path("retrieval_v2_3_2_exact_page_id_audit.json").read_text(encoding="utf-8")
    )["results"]

    audit_by_id = {}
    for item in audit:
        audit_by_id.setdefault(str(item["claim_id"]), []).append(item)

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row
    results = []

    try:
        for claim in missed:
            claim_tokens = tokens(claim["claim"])
            cid = str(claim["id"])

            for gold in audit_by_id.get(cid, []):
                for match in gold.get("matches", []):
                    page_id = str(match["page_id"])

                    for check in match.get("sentence_checks", []):
                        if not check["found"]:
                            continue

                        sid = str(check["sentence_id"])

                        for candidate in claim.get("candidates", []):
                            phrase = candidate.get("text", "").strip()
                            phrase_terms = tokens(phrase)
                            context_terms = [
                                t for t in claim_tokens
                                if t not in set(phrase_terms)
                            ]

                            if not phrase_terms or not context_terms:
                                continue

                            title_query = (
                                'page_title : "' +
                                phrase.replace('"', '""') + '"'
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
                                      AND evidence MATCH ?
                                    ORDER BY score
                                    LIMIT ?
                                """, (title_query, context_query, LIMIT)).fetchall()

                                target = [
                                    i for i, row in enumerate(rows, 1)
                                    if str(row["page_id"]) == page_id
                                    and str(row["sentence_id"]) == sid
                                ]

                                results.append({
                                    "claim_id": claim["id"],
                                    "gold_title": gold["gold_title"],
                                    "candidate": phrase,
                                    "gold_page_id": page_id,
                                    "gold_sentence_id": sid,
                                    "returned_rows": len(rows),
                                    "target_found": bool(target),
                                    "rank_within_limit": target[0] if target else None,
                                    "search_limit": LIMIT,
                                    "status": (
                                        "FOUND_IN_TOP_10000" if target
                                        else "NOT_IN_TOP_10000"
                                    )
                                })

                            except sqlite3.OperationalError as exc:
                                results.append({
                                    "claim_id": claim["id"],
                                    "candidate": phrase,
                                    "error": str(exc)
                                })

    finally:
        con.close()

    valid = [x for x in results if "status" in x]

    output = {
        "method": "Direct FTS5 BM25 query, rank computed in Python",
        "search_limit": LIMIT,
        "tests": len(valid),
        "found_within_limit": sum(x["target_found"] for x in valid),
        "not_found_within_limit": sum(not x["target_found"] for x in valid),
        "results": results
    }

    Path("retrieval_v2_3_6_1_bm25_rank_audit.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.6.1 CORRECTED BM25 AUDIT ==========")
    print(json.dumps({k: v for k, v in output.items() if k != "results"}, indent=2))

    for x in valid:
        print(
            "\nID:", x["claim_id"],
            "| Candidate:", x["candidate"],
            "| Gold:", x["gold_title"],
            "| Rank:", x["rank_within_limit"],
            "| Status:", x["status"]
        )

    print("\nSaved: retrieval_v2_3_6_1_bm25_rank_audit.json")

if __name__ == "__main__":
    main()
