import json
import re
import sqlite3
import unicodedata
from pathlib import Path

DB = r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db"
V22_FILE = Path("retrieval_v2_2_protected_expansion_98.json")
CANDIDATE_FILE = Path("retrieval_v2_candidate_generator_test.json")
OUTPUT_FILE = Path("retrieval_v2_3_11_full_98.json")
QUERY_LIMIT = 1000

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "being", "in", "on", "at", "to", "of", "for", "from", "by",
    "with", "and", "or", "but", "as", "it", "its", "this", "that",
    "these", "those", "do", "does", "did", "has", "have", "had",
    "can", "could", "will", "would", "should", "located"
}

def tokens(text):
    text = unicodedata.normalize("NFC", str(text).lower())
    raw = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return list(dict.fromkeys(
        t for t in raw if len(t) > 1 and t not in STOPWORDS
    ))[:30]

def evidence_key(item):
    return str(item["page_id"]), str(item["sentence_id"])

def gold_groups(record):
    groups = []
    for group in record.get("gold_evidence", []):
        pairs = {
            (str(pair[0]), str(pair[1]))
            for pair in group
            if isinstance(pair, list) and len(pair) >= 2
        }
        if pairs:
            groups.append(pairs)
    return groups

def evaluate(records, evidence_by_id, k):
    hits = complete = 0
    recalls = []

    for record in records:
        retrieved = {
            evidence_key(x)
            for x in evidence_by_id[str(record["id"])][:k]
        }
        groups = gold_groups(record)

        if any(group & retrieved for group in groups):
            hits += 1

        if any(group.issubset(retrieved) for group in groups):
            complete += 1

        group_recalls = [
            len(group & retrieved) / len(group)
            for group in groups
        ]
        recalls.append(max(group_recalls) if group_recalls else 0.0)

    total = len(records)
    return {
        "claims": total,
        "k": k,
        "hit": hits,
        "hit_percent": round(hits / total * 100, 2),
        "complete": complete,
        "complete_percent": round(complete / total * 100, 2),
        "macro_gold_sentence_recall": round(sum(recalls) / total, 4)
    }

def main():
    v22_data = json.loads(V22_FILE.read_text(encoding="utf-8"))
    records = v22_data["results"]

    candidate_records = json.loads(
        CANDIDATE_FILE.read_text(encoding="utf-8")
    )
    candidates_by_id = {
        str(x["id"]): x for x in candidate_records
    }

    v1_results = {}
    v22_results = {}
    v23_results = {}
    output_records = []
    candidate_claims = 0
    query_errors = 0

    con = sqlite3.connect(DB, timeout=60)
    con.row_factory = sqlite3.Row

    try:
        for index, record in enumerate(records, 1):
            cid = str(record["id"])
            claim = record["claim"]

            protected = record["V1_top5"]
            v22_top20 = record["V2_2_top20"]

            v1_results[cid] = protected
            v22_results[cid] = v22_top20

            claim_terms = tokens(claim)
            additions = {}
            candidate_record = candidates_by_id.get(cid)
            candidates = (
                candidate_record.get("candidates", [])
                if candidate_record else []
            )

            if candidates:
                candidate_claims += 1

            protected_keys = {evidence_key(x) for x in protected}

            for candidate in candidates:
                phrase = candidate.get("text", "").strip()
                phrase_terms = tokens(phrase)

                context_terms = [
                    t for t in claim_terms
                    if t not in set(phrase_terms)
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

                try:
                    found = con.execute("""
                        SELECT page_title, page_id, sentence_id, sentence,
                               bm25(evidence, 5.0, 1.0) AS bm25_score
                        FROM evidence
                        WHERE page_title MATCH ?
                           OR evidence MATCH ?
                        ORDER BY bm25_score ASC
                        LIMIT ?
                    """, (title_query, context_query, QUERY_LIMIT)).fetchall()

                except sqlite3.OperationalError as exc:
                    query_errors += 1
                    print("QUERY ERROR:", cid, phrase, str(exc))
                    continue

                for row in found:
                    key = (
                        str(row["page_id"]),
                        str(row["sentence_id"])
                    )

                    if key in protected_keys:
                        continue

                    title_terms = set(tokens(row["page_title"]))
                    phrase_set = set(phrase_terms)
                    sentence_terms = set(tokens(row["sentence"]))

                    title_coverage = (
                        len(phrase_set & title_terms) / len(phrase_set)
                        if phrase_set else 0.0
                    )
                    claim_overlap = (
                        len(set(claim_terms) & sentence_terms)
                        / len(set(claim_terms))
                        if claim_terms else 0.0
                    )

                    score = 100.0 * title_coverage + 20.0 * claim_overlap

                    item = {
                        "page_title": row["page_title"],
                        "page_id": key[0],
                        "sentence_id": key[1],
                        "evidence": row["sentence"],
                        "source": "V2.3.11_OR_unified_reranking",
                        "candidate_source": phrase,
                        "bm25_score": float(row["bm25_score"]),
                        "title_coverage": round(title_coverage, 4),
                        "claim_overlap": round(claim_overlap, 4),
                        "unified_score": round(score, 4)
                    }

                    previous = additions.get(key)
                    if (
                        previous is None
                        or item["unified_score"] > previous["unified_score"]
                    ):
                        additions[key] = item

            ranked = sorted(
                additions.values(),
                key=lambda x: (
                    -x["unified_score"],
                    -x["title_coverage"],
                    -x["claim_overlap"],
                    x["bm25_score"]
                )
            )

            combined = protected + ranked
            v23_results[cid] = combined

            output_records.append({
                "id": record["id"],
                "claim": claim,
                "gold_evidence": record["gold_evidence"],
                "V1_top5": protected,
                "V2_2_top20": v22_top20,
                "candidate_count": len(candidates),
                "unique_additions": len(ranked),
                "V2_3_11_top50": combined[:50]
            })

            if index % 10 == 0 or index == len(records):
                print(
                    f"Processed {index}/{len(records)}"
                    f" | ID {cid}"
                    f" | candidates {len(candidates)}"
                    f" | additions {len(ranked)}"
                )

    finally:
        con.close()

    preserved = all(
        v23_results[str(r["id"])][:5] == v1_results[str(r["id"])]
        for r in records
    )

    metrics = {
        "V1": {"5": evaluate(records, v1_results, 5)},
        "V2.2": {
            str(k): evaluate(records, v22_results, k)
            for k in (5, 10, 20)
        },
        "V2.3.11": {
            str(k): evaluate(records, v23_results, k)
            for k in (5, 10, 20)
        }
    }

    v22_hit20 = {
        str(r["id"]): any(
            evidence_key(e) in set().union(*gold_groups(r))
            for e in v22_results[str(r["id"])][:20]
        )
        for r in records
    }
    v23_hit20 = {
        str(r["id"]): any(
            evidence_key(e) in set().union(*gold_groups(r))
            for e in v23_results[str(r["id"])][:20]
        )
        for r in records
    }

    transitions = {
        "both_hit": sum(v22_hit20[x] and v23_hit20[x] for x in v22_hit20),
        "V2_2_only": sum(v22_hit20[x] and not v23_hit20[x] for x in v22_hit20),
        "V2_3_11_only": sum(not v22_hit20[x] and v23_hit20[x] for x in v22_hit20),
        "both_miss": sum(not v22_hit20[x] and not v23_hit20[x] for x in v22_hit20)
    }

    output = {
        "method": "V2.3.11 full 98-claim OR retrieval + unified reranking",
        "evaluated": len(records),
        "claims_with_candidates": candidate_claims,
        "claims_without_candidates": len(records) - candidate_claims,
        "query_errors": query_errors,
        "query_limit_per_candidate": QUERY_LIMIT,
        "v1_top5_preserved_all": preserved,
        "metrics": metrics,
        "top20_hit_transitions": transitions,
        "results": output_records
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n========== V2.3.11 FULL EVALUATION ==========")
    print(json.dumps(output, ensure_ascii=False, indent=2)[:12000])
    print("\nSaved:", OUTPUT_FILE)
    print("V1 Top5 preserved:", preserved)

if __name__ == "__main__":
    main()
