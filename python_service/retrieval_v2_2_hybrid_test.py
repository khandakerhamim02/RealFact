import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB_PATH = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "being", "in", "on", "at", "to", "of", "for", "from", "by",
    "with", "and", "or", "but", "as", "it", "its", "this", "that",
    "these", "those", "do", "does", "did", "has", "have", "had",
    "can", "could", "will", "would", "should", "located"
}

MONTHS = {
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december"
}


def raw_tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"[^\W_]+", text, flags=re.UNICODE)


def tokens(text):
    return list(dict.fromkeys(
        t for t in raw_tokens(text)
        if len(t) > 1 and t not in STOPWORDS
    ))[:30]


def gold_groups(row):
    groups = []
    for group in row.get("gold_evidence", []):
        pairs = set()
        for item in group:
            if isinstance(item, list) and len(item) >= 4:
                if item[2] is not None and item[3] is not None:
                    pairs.add((str(item[2]), str(item[3])))
        if pairs:
            groups.append(pairs)
    return groups


def evaluate(rows, results, k):
    hits = 0
    complete = 0
    recalls = []

    for row in rows:
        retrieved = {
            (x["page_id"], str(x["sentence_id"]))
            for x in results[row["id"]][:k]
        }

        groups = row["groups"]

        if any(group & retrieved for group in groups):
            hits += 1

        if any(group.issubset(retrieved) for group in groups):
            complete += 1

        group_recalls = [
            len(group & retrieved) / len(group)
            for group in groups
        ]
        recalls.append(max(group_recalls) if group_recalls else 0.0)

    total = len(rows)
    return {
        "k": k,
        "hit": hits,
        "hit_percent": round(hits / total * 100, 2),
        "complete": complete,
        "complete_percent": round(complete / total * 100, 2),
        "macro_gold_sentence_recall": round(
            sum(recalls) / total, 4
        )
    }


def main():
    with open("retrieval_v3_hybrid_candidate_generator_153.json",
              encoding="utf-8") as f:
        candidate_records = json.load(f)

    fever = {}
    with open("fever_rank1_evaluation_300.jsonl",
              encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                fever[row["id"]] = row

    rows = []
    v1_results = {}
    expanded_results = {}

    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row

    try:
        for record in candidate_records:
            claim_id = record["id"]
            source = fever.get(claim_id)

            if not source:
                continue

            groups = gold_groups(source)
            if not groups:
                continue

            v1 = source.get("api_response", {}).get("evidence", [])[:5]

            protected = []
            seen = set()

            for item in v1:
                key = (
                    str(item["page_id"]),
                    str(item["sentence_id"])
                )
                if key in seen:
                    continue
                seen.add(key)

                protected.append({
                    "page_title": item["page_title"],
                    "page_id": key[0],
                    "sentence_id": key[1],
                    "evidence": item["evidence"],
                    "source": "V1"
                })

            additions = {}

            claim_terms = set(tokens(source["claim"]))

            for candidate in record.get("candidates", []):
                phrase = candidate.get("text", "").strip()
                phrase_terms = tokens(phrase)

                if not phrase_terms:
                    continue

                if all(t in MONTHS or t.isdigit()
                       for t in phrase_terms):
                    continue

                context_terms = [
                    t for t in tokens(source["claim"])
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
                    found = con.execute("""
                        SELECT page_title, page_id, sentence_id,
                               sentence,
                               bm25(evidence, 5.0, 1.0) AS score
                        FROM evidence
                        WHERE page_title MATCH ?
                          AND evidence MATCH ?
                        ORDER BY score
                        LIMIT 100
                    """, (title_query, context_query)).fetchall()
                except sqlite3.OperationalError:
                    continue

                for item in found:
                    key = (
                        str(item["page_id"]),
                        str(item["sentence_id"])
                    )

                    if key in seen:
                        continue

                    sentence_terms = set(tokens(item["sentence"]))
                    overlap = (
                        len(sentence_terms & claim_terms) /
                        len(claim_terms) if claim_terms else 0.0
                    )

                    if key not in additions:
                        additions[key] = {
                            "page_title": item["page_title"],
                            "page_id": key[0],
                            "sentence_id": key[1],
                            "evidence": item["sentence"],
                            "source": "V2.2_entity_expansion",
                            "candidate": phrase,
                            "overlap": round(overlap, 4),
                            "bm25_score": float(item["score"])
                        }

            # Protected V1 evidence always stays first.
            # Entity additions are appended, never allowed to displace V1.
            combined = protected + list(additions.values())

            v1_results[claim_id] = protected
            expanded_results[claim_id] = combined

            rows.append({
                "id": claim_id,
                "claim": source["claim"],
                "groups": groups
            })

    finally:
        con.close()

    if not rows:
        raise RuntimeError("No verifiable claims found.")

    print("\n========== V1 BASELINE ==========")
    for k in (5,):
        print(json.dumps(evaluate(rows, v1_results, k), indent=2))

    print("\n========== V2.2 PROTECTED EXPANSION ==========")
    metrics = {}
    for k in (5, 10, 20):
        metrics[str(k)] = evaluate(rows, expanded_results, k)
        print(json.dumps(metrics[str(k)], indent=2))

    # Verify that V2.2 preserves every V1 Top-5 result.
    preserved = all(
        expanded_results[row["id"]][:5] == v1_results[row["id"]]
        for row in rows
    )

    output = {
        "method": "V2.2 Protected V1 + Entity Expansion",
        "evaluated": len(rows),
        "v1_top5_preserved": preserved,
        "V1_metrics": evaluate(rows, v1_results, 5),
        "V2_2_metrics": metrics,
        "results": []
    }

    for row in rows:
        claim_id = row["id"]
        output["results"].append({
            "id": claim_id,
            "claim": row["claim"],
            "gold_evidence": [
                [list(pair) for pair in group]
                for group in row["groups"]
            ],
            "V1_top5": v1_results[claim_id],
            "V2_2_top20": expanded_results[claim_id][:20]
        })

    with open("retrieval_v3_hybrid_retrieval_results_98.json",
              "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("\nV1 Top 5 preserved:", preserved)
    print("Saved: retrieval_v3_hybrid_retrieval_results_98.json")


if __name__ == "__main__":
    main()

