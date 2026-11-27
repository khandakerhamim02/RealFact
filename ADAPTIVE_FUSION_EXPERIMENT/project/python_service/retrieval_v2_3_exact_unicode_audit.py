import json
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
INPUT = Path("retrieval_v2_3_gold_db_audit.json")
OUTPUT = Path("retrieval_v2_3_exact_unicode_audit.json")


def norm(value):
    return unicodedata.normalize("NFC", str(value)).casefold()


def main():
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row

    results = []

    try:
        for claim in data["claims"]:
            pages = []

            for gold in claim["gold_pages"]:
                slug = gold["gold_title_slug"]
                decoded = gold["decoded_title"]
                sentence_ids = gold["gold_sentence_ids"]

                rows = con.execute("""
                    SELECT DISTINCT page_title, page_id
                    FROM evidence
                    WHERE page_id = ?
                """, (slug,)).fetchall()

                normalized_matches = []

                if not rows:
                    candidates = con.execute("""
                        SELECT DISTINCT page_title, page_id
                        FROM evidence
                        WHERE page_title = ?
                           OR page_title = ? COLLATE NOCASE
                        LIMIT 20
                    """, (decoded, decoded)).fetchall()

                    normalized_matches = [
                        x for x in candidates
                        if norm(x["page_title"]) == norm(decoded)
                    ]
                else:
                    normalized_matches = [
                        x for x in rows
                        if norm(x["page_title"]) == norm(decoded)
                    ]

                exact_page_checks = []

                for page in normalized_matches:
                    checks = []

                    for sid in sentence_ids:
                        found = con.execute("""
                            SELECT 1
                            FROM evidence
                            WHERE page_id = ?
                              AND sentence_id = ?
                            LIMIT 1
                        """, (str(page["page_id"]), str(sid))).fetchone()

                        checks.append({
                            "sentence_id": sid,
                            "found": found is not None
                        })

                    exact_page_checks.append({
                        "page_title": page["page_title"],
                        "page_id": str(page["page_id"]),
                        "sentence_checks": checks
                    })

                pages.append({
                    "gold_title": decoded,
                    "gold_slug": slug,
                    "normalized_exact_page_found": bool(exact_page_checks),
                    "exact_page_matches": exact_page_checks
                })

            results.append({
                "id": claim["id"],
                "claim": claim["claim"],
                "gold_pages": pages
            })

    finally:
        con.close()

    total_pages = sum(len(x["gold_pages"]) for x in results)
    exact_pages = sum(
        1 for x in results for p in x["gold_pages"]
        if p["normalized_exact_page_found"]
    )

    sentence_checks = [
        s
        for x in results
        for p in x["gold_pages"]
        for match in p["exact_page_matches"]
        for s in match["sentence_checks"]
    ]

    summary = {
        "claims": len(results),
        "gold_pages": total_pages,
        "normalized_exact_pages_found": exact_pages,
        "exact_gold_sentences_found": sum(
            1 for x in sentence_checks if x["found"]
        ),
        "exact_gold_sentences_checked": len(sentence_checks)
    }

    OUTPUT.write_text(
        json.dumps({
            "method": "NFC normalized exact page_id/title audit",
            "summary": summary,
            "claims": results
        }, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== EXACT UNICODE AUDIT ==========")
    print(json.dumps(summary, indent=2))

    for claim in results:
        for page in claim["gold_pages"]:
            print(
                "\nID:", claim["id"],
                "| Gold:", page["gold_title"],
                "| Exact page:", page["normalized_exact_page_found"],
                "| Matches:", page["exact_page_matches"]
            )

    print("\nSaved:", OUTPUT)


if __name__ == "__main__":
    main()
