import json

path = "pilot_30_results.jsonl"

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

print("===== DISAGREEMENT ANALYSIS =====")

for r in rows:
    gold = r["gold_label"]
    nli = r["nli_prediction"]
    gpt = r["gpt_prediction"]
    fusion = r["fusion_prediction"]

    if nli != gpt:
        print("\nID:", r["id"])
        print("Gold:", gold)
        print("NLI:", nli, "| Correct:", nli == gold)
        print("GPT:", gpt, "| Correct:", gpt == gold)
        print("Fusion:", fusion, "| Correct:", fusion == gold)
        print("Gold Evidence Hit@5:", r.get("gold_evidence_hit_at_5"))

print("\n===== SUMMARY =====")

disagreements = [r for r in rows if r["nli_prediction"] != r["gpt_prediction"]]

print("Total disagreements:", len(disagreements))
print("GPT correct, NLI wrong:",
      sum(r["gpt_prediction"] == r["gold_label"] and
          r["nli_prediction"] != r["gold_label"] for r in disagreements))

print("NLI correct, GPT wrong:",
      sum(r["nli_prediction"] == r["gold_label"] and
          r["gpt_prediction"] != r["gold_label"] for r in disagreements))

print("Both wrong:",
      sum(r["nli_prediction"] != r["gold_label"] and
          r["gpt_prediction"] != r["gold_label"] for r in disagreements))

print("Fusion correct:",
      sum(r["fusion_prediction"] == r["gold_label"] for r in disagreements))
