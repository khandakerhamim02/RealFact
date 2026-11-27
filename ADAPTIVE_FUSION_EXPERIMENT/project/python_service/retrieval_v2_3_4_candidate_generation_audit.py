import json
from pathlib import Path

missed = json.loads(Path("retrieval_v2_3_missed_claims.json").read_text(encoding="utf-8"))["claims"]
v22 = json.loads(Path("retrieval_v2_2_protected_expansion_98.json").read_text(encoding="utf-8"))["results"]
audit = json.loads(Path("retrieval_v2_3_2_exact_page_id_audit.json").read_text(encoding="utf-8"))["results"]

v22_by_id = {str(x["id"]): x for x in v22}
audit_by_id = {}

for item in audit:
    audit_by_id.setdefault(str(item["claim_id"]), []).append(item)

report = []

for claim in missed:
    cid = str(claim["id"])
    result = v22_by_id.get(cid, {})
    gold_pages = audit_by_id.get(cid, [])

    gold_ids = {
        str(m["page_id"])
        for page in gold_pages
        for m in page.get("matches", [])
    }

    expansions = [
        x for x in result.get("V2_2_top20", [])
        if x.get("source") == "V2.2_entity_expansion"
    ]

    expansion_rows = []
    for x in expansions:
        expansion_rows.append({
            "candidate": x.get("candidate"),
            "page_title": x.get("page_title"),
            "page_id": x.get("page_id"),
            "sentence_id": x.get("sentence_id"),
            "is_gold_page": str(x.get("page_id")) in gold_ids,
            "evidence": x.get("evidence")
        })

    report.append({
        "id": claim["id"],
        "claim": claim["claim"],
        "candidate_phrases": claim.get("candidates", []),
        "gold_pages": [
            {
                "title": p["gold_title"],
                "page_id": m["page_id"]
            }
            for p in gold_pages
            for m in p.get("matches", [])
        ],
        "gold_page_in_v22_top20": any(
            x["is_gold_page"] for x in expansion_rows
        ),
        "v22_expansion_candidates": expansion_rows
    })

output = {
    "claims_checked": len(report),
    "gold_page_recovered_in_expansion": sum(
        x["gold_page_in_v22_top20"] for x in report
    ),
    "results": report
}

Path("retrieval_v2_3_4_candidate_generation_audit.json").write_text(
    json.dumps(output, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("\n========== V2.3.4 CANDIDATE GENERATION AUDIT ==========")
print("Claims checked:", output["claims_checked"])
print("Gold pages recovered in V2.2 expansion:",
      output["gold_page_recovered_in_expansion"], "/", len(report))

for x in report:
    print("\nID:", x["id"], "|", x["claim"])
    print("Candidate phrases:",
          [c.get("text") for c in x["candidate_phrases"]])
    print("Gold pages:",
          [p["title"] for p in x["gold_pages"]])
    print("Gold page recovered:",
          x["gold_page_in_v22_top20"])

    for e in x["v22_expansion_candidates"]:
        print(
            "  Candidate:", e["candidate"],
            "| Page:", e["page_title"],
            "| Gold:", e["is_gold_page"]
        )

print("\nSaved: retrieval_v2_3_4_candidate_generation_audit.json")
