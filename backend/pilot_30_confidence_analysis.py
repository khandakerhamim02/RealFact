import json

results_path = "pilot_30_results.jsonl"
source_path = "../python_service/fever_rank1_evaluation_300.jsonl"

with open(results_path, encoding="utf-8") as f:
    results = [json.loads(line) for line in f if line.strip()]

with open(source_path, encoding="utf-8") as f:
    source = {
        str(r["id"]): r
        for r in map(json.loads, f)
    }

print("===== DISAGREEMENT CONFIDENCE ANALYSIS =====")

for r in results:
    if r["nli_prediction"] == r["gpt_prediction"]:
        continue

    original = source[str(r["id"])]
    ml = original["api_response"]["ml"]

    print("\nID:", r["id"])
    print("Claim:", r["claim"])
    print("Gold:", r["gold_label"])

    print("NLI prediction:", r["nli_prediction"])
    print("NLI probabilities:", ml.get("probabilities"))

    print("GPT prediction:", r["gpt_prediction"])
    print("GPT confidence:", r["gpt_confidence"])

    print("Fusion prediction:", r["fusion_prediction"])
    print("Fusion rationale:", r.get("fusion_rationale"))

    print("Gold Evidence Hit@5:", r.get("gold_evidence_hit_at_5"))
