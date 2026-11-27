import json
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
INPUT = Path("retrieval_v2_3_gold_db_audit.json")
OUTPUT = Path("retrieval_v2_3_1_unicode_safe_audit.json")


def norm(value):
    return unicodedata.normalize("NFC", str(value)).casefold()


def main():
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row

    results = []

    try:
        for claim in data["claims"]:
            for gold in claim["gold_pages"]:
                title = gold["decoded_title"]
                slug = gold["gold_title_slug"]
                sentence_ids = gold["gold_sentence_ids"]

                query = 'page_title : "' + title.replace('"', '""') + '"'

                try:
                    candidates = con.execute("""
                        SELECT DISTINCT page_title, page_id
                        FROM evidence
                        WHERE evidence MATCH ?
                        LIMIT 200
                    """, (query,)).fetchall()
                except sqlite3.OperationalError:
                    candidates = []

                exact = [
                    x for x in candidates
                    if norm(x["page_title"]) == norm(title)
                    or norm(x["page_id"]) == norm(slug)
                ]

                checks = []

                for page in exact:
                    sentence_results = []

                    for sid in sentence_ids:
                        found = con.execute("""
                            SELECT 1 FROM evidence
                            WHERE page_id = ? AND sentence_id = ?
                            LIMIT 1
                        """, (str(page["page_id"]), str(sid))).fetchone()

                        sentence_results.append({
                            "sentence_id": sid,
                            "found": found is not None
                        })

                    checks.append({
                        "page_title": page["page_title"],
                        "page_id": str(page["page_id"]),
                        "sentence_checks": sentence_results
                    })

                results.append({
                    "claim_id": claim["id"],
                    "claim": claim["claim"],
                    "gold_title": title,
                    "gold_slug": slug,
                    "unicode_safe_exact_match": bool(exact),
                    "matches": checks,
                    "fts_candidates": [
                        {
                            "page_title": x["page_title"],
                            "page_id": str(x["page_id"])
                        }
                        for x in candidates[:20]
                    ]
                })

    finally:
        con.close()

    summary = {
        "gold_pages_checked": len(results),
        "unicode_safe_exact_matches": sum(
            x["unicode_safe_exact_match"] for x in results
        ),
        "still_unmatched": sum(
            not x["unicode_safe_exact_match"] for x in results
        )
    }

    OUTPUT.write_text(json.dumps({
        "method": "FTS5 candidates with NFC normalized exact comparison",
        "summary": summary,
        "results": results
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n========== V2.3.1 UNICODE SAFE AUDIT ==========")
    print(json.dumps(summary, indent=2))

    for x in results:
        if not x["unicode_safe_exact_match"]:
            print("\nUNMATCHED:", x["claim_id"], x["gold_title"])
            print("FTS candidates:", x["fts_candidates"])

    print("\nSaved:", OUTPUT)


if __name__ == "__main__":
    main()
