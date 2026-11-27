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
            cid = str(claim["id"])
            claim_tokens = tokens(claim["claim"])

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
                                target = con.execute("""
                                    SELECT bm25(evidence, 5.0, 1.0) AS score
                                    FROM evidence
                                    WHERE page_title MATCH ?
                                      AND evidence MATCH ?
                                      AND page_id = ?
                                      AND sentence_id = ?
                                    LIMIT 1
                                """, (
                                    title_query, context_query, page_id, sid
                                )).fetchone()

                                if target is None:
                                    continue

                                target_score = float(target["score"])

                                count = con.execute("""
                                    WITH matched AS (
                                        SELECT bm25(evidence, 5.0, 1.0) AS score
                                        FROM evidence
                                        WHERE page_title MATCH ?
                                          AND evidence MATCH ?
                                    )
                                    SELECT
                                        SUM(CASE WHEN score < ? THEN 1 ELSE 0 END) AS before_count,
                                        SUM(CASE WHEN score = ? THEN 1 ELSE 0 END) AS tie_count,
                                        COUNT(*) AS total
                                    FROM matched
                                """, (
                                    title_query, context_query,
                                    target_score, target_score
                                )).fetchone()

                                rank_min = int(count["before_count"] or 0) + 1
                                tie_count = int(count["tie_count"] or 0)

                                results.append({
                                    "claim_id": claim["id"],
                                    "claim": claim["claim"],
                                    "gold_title": gold["gold_title"],
                                    "page_id": page_id,
                                    "sentence_id": sid,
                                    "candidate": phrase,
                                    "bm25_score": target_score,
                                    "best_possible_rank": rank_min,
                                    "worst_possible_rank": rank_min + tie_count - 1,
                                    "total_matching_rows": int(count["total"]),
                                    "within_top_100": rank_min <= 100
                                })

                            except sqlite3.OperationalError as exc:
                                results.append({
                                    "claim_id": claim["id"],
                                    "candidate": phrase,
                                    "error": str(exc)
                                })

    finally:
        con.close()

    valid = [x for x in results if "best_possible_rank" in x]

    output = {
        "method": "BM25 rank of exact Gold sentence under V2.2 title and context query",
        "gold_sentence_query_matches": len(valid),
        "within_top_100": sum(x["within_top_100"] for x in valid),
        "beyond_top_100": sum(not x["within_top_100"] for x in valid),
        "results": results
    }

    Path("retrieval_v2_3_6_bm25_rank_audit.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.6 BM25 RANK AUDIT ==========")
    print("Gold sentence query matches:", len(valid))
    print("Within Top-100:", output["within_top_100"])
    print("Beyond Top-100:", output["beyond_top_100"])

    for x in results:
        if "best_possible_rank" in x:
            print(
                "\nID:", x["claim_id"],
                "| Candidate:", x["candidate"],
                "| Gold:", x["gold_title"],
                "| Sentence:", x["sentence_id"],
                "| Rank:", x["best_possible_rank"],
                "| Ties:", x["worst_possible_rank"],
                "| Total:", x["total_matching_rows"]
            )
        else:
            print("\nDiagnostic error:", x)

    print("\nSaved: retrieval_v2_3_6_bm25_rank_audit.json")

if __name__ == "__main__":
    main()
