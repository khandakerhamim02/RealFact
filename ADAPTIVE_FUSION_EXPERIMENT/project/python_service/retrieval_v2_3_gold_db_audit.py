import json
import sqlite3
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
MISSED_FILE = Path("retrieval_v2_3_missed_claims.json")
FEVER_FILE = Path("fever_rank1_evaluation_300.jsonl")
OUTPUT = Path("retrieval_v2_3_gold_db_audit.json")


def decode_title(slug):
    title = str(slug).replace("_", " ")
    replacements = {
        "-LRB-": "(",
        "-RRB-": ")",
        "-LSB-": "[",
        "-RSB-": "]",
        "-LCB-": "{",
        "-RCB-": "}"
    }
    for old, new in replacements.items():
        title = title.replace(old, new)
    return title


def main():
    missed_data = json.loads(MISSED_FILE.read_text(encoding="utf-8"))
    missed_ids = {str(x["id"]) for x in missed_data["claims"]}

    fever = {}
    with FEVER_FILE.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                if str(row["id"]) in missed_ids:
                    fever[str(row["id"])] = row

    if len(fever) != len(missed_ids):
        raise RuntimeError(
            f"Expected {len(missed_ids)} FEVER records, found {len(fever)}"
        )

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row

    results = []

    try:
        for missed in missed_data["claims"]:
            claim_id = str(missed["id"])
            row = fever[claim_id]
            gold_pages = {}

            for group in row.get("gold_evidence", []):
                for item in group:
                    if not isinstance(item, list) or len(item) < 4:
                        continue
                    if item[2] is None or item[3] is None:
                        continue

                    slug = str(item[2])
                    sentence_id = str(item[3])
                    gold_pages.setdefault(slug, set()).add(sentence_id)

            page_results = []

            for slug, sentence_ids in gold_pages.items():
                decoded = decode_title(slug)

                exact_rows = con.execute("""
                    SELECT DISTINCT page_title, page_id
                    FROM evidence
                    WHERE page_title = ? COLLATE NOCASE
                    LIMIT 20
                """, (decoded,)).fetchall()

                phrase_query = (
                    'page_title : "' +
                    decoded.replace('"', '""') + '"'
                )

                try:
                    phrase_rows = con.execute("""
                        SELECT DISTINCT page_title, page_id
                        FROM evidence
                        WHERE evidence MATCH ?
                        LIMIT 50
                    """, (phrase_query,)).fetchall()
                except sqlite3.OperationalError:
                    phrase_rows = []

                matching_rows = exact_rows if exact_rows else phrase_rows

                sentence_checks = []

                for page in matching_rows:
                    for sid in sorted(sentence_ids):
                        found = con.execute("""
                            SELECT 1
                            FROM evidence
                            WHERE page_id = ?
                              AND sentence_id = ?
                            LIMIT 1
                        """, (str(page["page_id"]), sid)).fetchone()

                        sentence_checks.append({
                            "sentence_id": sid,
                            "found": found is not None
                        })

                page_results.append({
                    "gold_title_slug": slug,
                    "decoded_title": decoded,
                    "gold_sentence_ids": sorted(sentence_ids),
                    "exact_title_found": bool(exact_rows),
                    "fts5_title_found": bool(phrase_rows),
                    "matched_db_titles": [
                        {
                            "page_title": x["page_title"],
                            "page_id": str(x["page_id"])
                        }
                        for x in matching_rows
                    ],
                    "sentence_checks": sentence_checks
                })

            results.append({
                "id": claim_id,
                "claim": missed["claim"],
                "gold_pages": page_results
            })

    finally:
        con.close()

    summary = {
        "claims_checked": len(results),
        "gold_pages_checked": sum(
            len(x["gold_pages"]) for x in results
        ),
        "exact_title_found": sum(
            1 for x in results for p in x["gold_pages"]
            if p["exact_title_found"]
        ),
        "fts5_title_found": sum(
            1 for x in results for p in x["gold_pages"]
            if p["fts5_title_found"]
        ),
        "gold_sentence_found": sum(
            1 for x in results for p in x["gold_pages"]
            for s in p["sentence_checks"] if s["found"]
        ),
        "gold_sentence_checked": sum(
            len(p["sentence_checks"])
            for x in results for p in x["gold_pages"]
        )
    }

    output = {
        "method": "FEVER Gold page and sentence database audit",
        "summary": summary,
        "claims": results
    }

    OUTPUT.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== GOLD DATABASE AUDIT ==========")
    print(json.dumps(summary, indent=2))

    for item in results:
        print("\nID:", item["id"], "|", item["claim"])
        if not item["gold_pages"]:
            print("  No annotated Gold page (likely NEI)")
        for page in item["gold_pages"]:
            print("  Gold:", page["decoded_title"])
            print("  Exact title:", page["exact_title_found"])
            print("  FTS5 title:", page["fts5_title_found"])
            print("  DB titles:", page["matched_db_titles"])
            print("  Sentences:", page["sentence_checks"])

    print("\nSaved:", OUTPUT)


if __name__ == "__main__":
    main()
