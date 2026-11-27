import json
import app

with open("retrieval_v1_baseline_3.json", "r", encoding="utf-8") as f:
    baseline = json.load(f)

all_results = []

for item in baseline:
    claim = item["claim"]

    print("\n" + "=" * 75)
    print("CLAIM:", claim)

    for evidence_item in item["evidence"]:
        result, _ = app.nli(
            claim,
            [{"evidence": evidence_item["evidence"]}]
        )

        record = {
            "claim": claim,
            "retrieval_rank": evidence_item["rank"],
            "page_title": evidence_item["page_title"],
            "sentence_id": evidence_item["sentence_id"],
            "evidence": evidence_item["evidence"],
            "nli_prediction": result["predictedLabel"],
            "nli_probabilities": result["probabilities"]
        }

        all_results.append(record)

        print(
            f"\nRank {record['retrieval_rank']} | "
            f"{record['page_title']} | "
            f"NLI: {record['nli_prediction']}"
        )
        print("Evidence:", record["evidence"])
        print("Probabilities:", record["nli_probabilities"])

with open("retrieval_v1_top5_nli_results.json", "w", encoding="utf-8") as f:
    json.dump(all_results, f, indent=2, ensure_ascii=False)

print("\nSaved: retrieval_v1_top5_nli_results.json")
print("Total NLI evaluations:", len(all_results))
