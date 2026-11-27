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


def fts_query(terms):
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)


def gold_groups(row):
    groups = []

    for group in row.get("gold_evidence", []):
        pairs = set()

        if not isinstance(group, list):
            continue

        for item in group:
            if (
                isinstance(item, list)
                and len(item) >= 4
                and item[2] is not None
                and item[3] is not None
            ):
                pairs.add((str(item[2]), str(item[3])))

        if pairs:
            groups.append(pairs)

    return groups


def evaluate(rows, selected):
    hit = 0
    complete = 0
    recalls = []

    for row in rows:
        groups = row["groups"]
        retrieved = {
            (x["page_id"], str(x["sentence_id"]))
            for x in selected.get(row["id"], [])
        }

        if any(group.intersection(retrieved) for group in groups):
            hit += 1

        if any(group.issubset(retrieved) for group in groups):
            complete += 1

        group_recalls = []
        for group in groups:
            group_recalls.append(
                len(group.intersection(retrieved)) / len(group)
            )

        recalls.append(max(group_recalls) if group_recalls else 0.0)

    total = len(rows)

    return {
        "evaluated": total,
        "evidence_hit_at_5": hit,
        "evidence_hit_at_5_percent": round(hit / total * 100, 2),
        "complete_evidence_set_at_5": complete,
        "complete_evidence_set_at_5_percent": round(
            complete / total * 100, 2
        ),
        "macro_gold_sentence_recall_at_5": round(
            sum(recalls) / total, 4
        )
    }


def main():
    candidate_file = Path("retrieval_v2_candidate_generator_test.json")
    fever_file = Path("fever_rank1_evaluation_300.jsonl")

    with candidate_file.open(encoding="utf-8") as f:
        candidate_records = json.load(f)

    fever_records = {}
    with fever_file.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                fever_records[row["id"]] = row

    evaluation_rows = []
    v1_results = {}
    entity_results = {}

    for candidate_record in candidate_records:
        claim_id = candidate_record["id"]
        source_row = fever_records.get(claim_id)

        if not source_row:
            continue

        groups = gold_groups(source_row)

        if not groups:
            continue

        v1_evidence = (
            source_row.get("api_response", {}).get("evidence", [])
        )

        v1_top5 = []
        for item in v1_evidence[:5]:
            v1_top5.append({
                "page_title": item["page_title"],
                "page_id": item["page_id"],
                "sentence_id": str(item["sentence_id"]),
                "evidence": item["evidence"],
                "score": float(item.get("retrieval_score", 0)),
                "source": "V1"
            })

        v1_results[claim_id] = v1_top5

        evaluation_rows.append({
            "id": claim_id,
            "claim": source_row["claim"],
            "groups": groups
        })

        claim_terms = set(tokens(source_row["claim"]))
        additions = {}

        for candidate in candidate_record.get("candidates", []):
            phrase = candidate.get("text", "").strip()
            phrase_terms = tokens(phrase)

            if not phrase_terms:
                continue

            # Avoid candidates consisting only of dates/months.
            if all(t in MONTHS or t.isdigit() for t in phrase_terms):
                continue

            context_terms = [
                t for t in tokens(source_row["claim"])
                if t not in set(phrase_terms)
            ]

            if not context_terms:
                continue

            title_query = (
                'page_title : "' + phrase.replace('"', '""') + '"'
            )
            context_query = fts_query(context_terms)

            try:
                with sqlite3.connect(DB_PATH, timeout=30) as con:
                    con.row_factory = sqlite3.Row

                    found = con.execute("""
                        SELECT page_title, page_id, sentence_id, sentence,
                               bm25(evidence, 5.0, 1.0) AS bm25_score
                        FROM evidence
                        WHERE page_title MATCH ?
                          AND evidence MATCH ?
                        ORDER BY bm25_score
                        LIMIT 100
                    """, (title_query, context_query)).fetchall()

            except sqlite3.OperationalError as exc:
                print("Search warning:", phrase, str(exc))
                continue

            for rank, item in enumerate(found, start=1):
                key = (str(item["page_id"]), str(item["sentence_id"]))

                if key in {
                    (x["page_id"], x["sentence_id"])
                    for x in v1_top5
                }:
                    continue

                sentence_terms = set(tokens(item["sentence"]))
                overlap = (
                    len(sentence_terms.intersection(claim_terms))
                    / len(claim_terms)
                    if claim_terms else 0.0
                )

                # Experimental additive score; V1 scores are preserved.
                entity_bonus = 10.0
                rank_bonus = max(0.0, 10.0 - rank)
                score = entity_bonus + overlap * 20.0 + rank_bonus

                previous = additions.get(key)

                if previous is None or score > previous["score"]:
                    additions[key] = {
                        "page_title": item["page_title"],
                        "page_id": str(item["page_id"]),
                        "sentence_id": str(item["sentence_id"]),
                        "evidence": item["sentence"],
                        "score": score,
                        "source": "V2.1_entity_addition",
                        "candidate": phrase,
                        "bm25_score": float(item["bm25_score"])
                    }

        # Keep all V1 top-five candidates and add new entity candidates.
        combined = list(v1_top5) + list(additions.values())

        combined.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        entity_results[claim_id] = combined[:5]

    if not evaluation_rows:
        raise RuntimeError("No verifiable claims were evaluated.")

    v1_metrics = evaluate(evaluation_rows, v1_results)
    v21_metrics = evaluate(evaluation_rows, entity_results)

    both_hit = v1_only = v21_only = both_miss = 0

    for row in evaluation_rows:
        claim_id = row["id"]
        groups = row["groups"]

        def is_hit(results):
            pairs = {
                (x["page_id"], str(x["sentence_id"]))
                for x in results.get(claim_id, [])
            }
            return any(group.intersection(pairs) for group in groups)

        a = is_hit(v1_results)
        b = is_hit(entity_results)

        if a and b:
            both_hit += 1
        elif a and not b:
            v1_only += 1
        elif not a and b:
            v21_only += 1
        else:
            both_miss += 1

    output = {
        "method": "V2.1 additive entity retrieval",
        "evaluated_claims": len(evaluation_rows),
        "V1_metrics": v1_metrics,
        "V2.1_metrics": v21_metrics,
        "transitions": {
            "both_hit": both_hit,
            "V1_only_hit": v1_only,
            "V2.1_only_hit": v21_only,
            "both_miss": both_miss
        },
        "results": []
    }

    for row in evaluation_rows:
        claim_id = row["id"]

        output["results"].append({
            "id": claim_id,
            "claim": row["claim"],
            "gold_evidence": [
                [list(pair) for pair in group]
                for group in row["groups"]
            ],
            "V1_top5": v1_results[claim_id],
            "V2_1_top5": entity_results[claim_id]
        })

    output_path = Path("retrieval_v2_1_additive_98.json")
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("\n========== V1 BASELINE ==========")
    print(json.dumps(v1_metrics, indent=2))

    print("\n========== V2.1 ADDITIVE RESULTS ==========")
    print(json.dumps(v21_metrics, indent=2))

    print("\n========== TRANSITIONS ==========")
    print(json.dumps(output["transitions"], indent=2))

    print("\nSaved:", output_path)


if __name__ == "__main__":
    main()
