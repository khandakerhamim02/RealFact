import json
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
INPUT = Path("retrieval_v2_3_gold_db_audit.json")
OUTPUT = Path("retrieval_v2_3_2_exact_page_id_audit.json")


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
                sentence_ids = [str(x) for x in gold["gold_sentence_ids"]]

                # First: exact page_id lookup.
                rows = con.execute("""
                    SELECT DISTINCT page_title, page_id
                    FROM evidence
                    WHERE page_id = ?
                """, (slug,)).fetchall()

                match_method = "exact_page_id"

                # Second: exact title lookup.
                if not rows:
                    rows = con.execute("""
                        SELECT DISTINCT page_title, page_id
                        FROM evidence
                        WHERE page_title = ? COLLATE NOCASE
                    """, (title,)).fetchall()
                    match_method = "exact_title"

                # Third: Unicode-normalized comparison among FTS candidates.
                if not rows:
                    query = 'page_title : "' + title.replace('"', '""') + '"'
                    try:
                        candidates = con.execute("""
                            SELECT DISTINCT page_title, page_id
                            FROM evidence
                            WHERE evidence MATCH ?
                            LIMIT 5000
                        """, (query,)).fetchall()
                    except sqlite3.OperationalError:
                        candidates = []

                    rows = [
                        x for x in candidates
                        if norm(x["page_title"]) == norm(title)
                        or norm(x["page_id"]) == norm(slug)
                    ]
                    match_method = "unicode_normalized_fts_candidate"

                matches = []

                for page in rows:
                    checks = []

                    for sid in sentence_ids:
                        found = con.execute("""
                            SELECT 1
                            FROM evidence
                            WHERE page_id = ? AND sentence_id = ?
                            LIMIT 1
                        """, (str(page["page_id"]), sid)).fetchone()

                        checks.append({
                            "sentence_id": sid,
                            "found": found is not None
                        })

                    matches.append({
                        "page_title": page["page_title"],
                        "page_id": str(page["page_id"]),
                        "sentence_checks": checks
                    })

                results.append({
                    "claim_id": claim["id"],
                    "claim": claim["claim"],
                    "gold_title": title,
                    "gold_page_slug": slug,
                    "matched": bool(matches),
                    "match_method": match_method if matches else "not_found",
                    "matches": matches
                })

    finally:
        con.close()

    summary = {
        "gold_pages_checked": len(results),
        "exact_page_matches": sum(x["matched"] for x in results),
        "unmatched_pages": sum(not x["matched"] for x in results),
        "gold_sentences_checked": sum(
            len(m["sentence_checks"])
            for x in results for m in x["matches"]
        ),
        "gold_sentences_found": sum(
            1
            for x in results
            for m in x["matches"]
            for s in m["sentence_checks"]
            if s["found"]
        )
    }

    OUTPUT.write_text(json.dumps({
        "method": "Exact page_id, exact title, then Unicode-normalized fallback",
        "summary": summary,
        "results": results
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n========== V2.3.2 CORRECTED AUDIT ==========")
    print(json.dumps(summary, indent=2))

    for x in results:
        print(
            "\nID:", x["claim_id"],
            "| Gold:", x["gold_title"],
            "| Found:", x["matched"],
            "| Method:", x["match_method"]
        )
        for m in x["matches"]:
            print("  DB page:", m["page_title"], "|", m["page_id"])
            print("  Sentences:", m["sentence_checks"])

    print("\nSaved:", OUTPUT)


if __name__ == "__main__":
    main()
