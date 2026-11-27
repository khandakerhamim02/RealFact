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

def raw_tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"[^\W_]+", text, flags=re.UNICODE)

def tokens(text):
    return list(dict.fromkeys(
        t for t in raw_tokens(text)
        if len(t) > 1 and t not in STOPWORDS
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
            claim_id = str(claim["id"])
            claim_tokens = tokens(claim["claim"])
            candidate_results = []

            gold_pages = audit_by_id.get(claim_id, [])

            for gold in gold_pages:
                for match in gold.get("matches", []):
                    page_id = str(match["page_id"])

                    for sentence_check in match.get("sentence_checks", []):
                        sid = str(sentence_check["sentence_id"])

                        sentence_row = con.execute("""
                            SELECT page_title, sentence
                            FROM evidence
                            WHERE page_id = ? AND sentence_id = ?
                            LIMIT 1
                        """, (page_id, sid)).fetchone()

                        if not sentence_row:
                            continue

                        for candidate in claim.get("candidates", []):
                            phrase = candidate.get("text", "").strip()
                            phrase_terms = tokens(phrase)

                            if not phrase_terms:
                                continue

                            context_terms = [
                                t for t in claim_tokens
                                if t not in set(phrase_terms)
                            ]

                            if not context_terms:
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
                                title_hit = con.execute("""
                                    SELECT 1 FROM evidence
                                    WHERE page_title MATCH ?
                                      AND page_id = ?
                                    LIMIT 1
                                """, (title_query, page_id)).fetchone()

                                context_hit = con.execute("""
                                    SELECT 1 FROM evidence
                                    WHERE page_id = ?
                                      AND sentence_id = ?
                                      AND evidence MATCH ?
                                    LIMIT 1
                                """, (page_id, sid, context_query)).fetchone()

                                combined_hit = con.execute("""
                                    SELECT 1 FROM evidence
                                    WHERE page_title MATCH ?
                                      AND evidence MATCH ?
                                      AND page_id = ?
                                      AND sentence_id = ?
                                    LIMIT 1
                                """, (title_query, context_query, page_id, sid)).fetchone()

                            except sqlite3.OperationalError as exc:
                                candidate_results.append({
                                    "candidate": phrase,
                                    "error": str(exc)
                                })
                                continue

                            candidate_results.append({
                                "gold_title": gold["gold_title"],
                                "gold_page_id": page_id,
                                "gold_sentence_id": sid,
                                "gold_sentence": sentence_row["sentence"],
                                "candidate": phrase,
                                "phrase_tokens": phrase_terms,
                                "context_terms": context_terms,
                                "title_match": title_hit is not None,
                                "context_match": context_hit is not None,
                                "combined_match": combined_hit is not None
                            })

            results.append({
                "id": claim["id"],
                "claim": claim["claim"],
                "results": candidate_results
            })

    finally:
        con.close()

    summary = {
        "claims_checked": len(results),
        "candidate_tests": sum(len(x["results"]) for x in results),
        "title_matches": sum(
            r.get("title_match", False)
            for x in results for r in x["results"]
        ),
        "context_matches": sum(
            r.get("context_match", False)
            for x in results for r in x["results"]
        ),
        "combined_matches": sum(
            r.get("combined_match", False)
            for x in results for r in x["results"]
        )
    }

    output = {
        "method": "Isolated title, context, and combined FTS5 matching",
        "summary": summary,
        "results": results
    }

    Path("retrieval_v2_3_5_title_context_audit.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.5 TITLE-CONTEXT AUDIT ==========")
    print(json.dumps(summary, indent=2))

    for item in results:
        print("\nID:", item["id"], "|", item["claim"])
        for r in item["results"]:
            print(
                "Candidate:", r.get("candidate"),
                "| Title:", r.get("title_match"),
                "| Context:", r.get("context_match"),
                "| Combined:", r.get("combined_match")
            )

    print("\nSaved: retrieval_v2_3_5_title_context_audit.json")

if __name__ == "__main__":
    main()
