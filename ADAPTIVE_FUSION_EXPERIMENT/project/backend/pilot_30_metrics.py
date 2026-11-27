import json
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

path = "pilot_30_results.jsonl"
labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

print("===== DATASET SUMMARY =====")
print("Successful claims:", len(rows))

for label in labels:
    print(label, ":", sum(r["gold_label"] == label for r in rows))

gold = [r["gold_label"] for r in rows]

for method, key in [
    ("NLI Only", "nli_prediction"),
    ("GPT Only", "gpt_prediction"),
    ("Evidence Fusion", "fusion_prediction")
]:
    pred = [r[key] for r in rows]

    print(f"\n===== {method} =====")
    print("Accuracy:", round(accuracy_score(gold, pred) * 100, 2), "%")
    print("Macro-F1:", round(
        f1_score(gold, pred, labels=labels, average="macro",
                 zero_division=0) * 100, 2
    ), "%")

    print(classification_report(
        gold, pred, labels=labels, zero_division=0, digits=4
    ))

    print("Confusion Matrix (rows=Gold, columns=Predicted):")
    print(confusion_matrix(gold, pred, labels=labels))

print("\n===== RETRIEVAL ANALYSIS =====")

verifiable = [
    r for r in rows
    if r["gold_label"] in ["SUPPORTS", "REFUTES"]
]

hits = [
    r for r in verifiable
    if r.get("gold_evidence_hit_at_5") is True
]

print("Verifiable claims:", len(verifiable))
print("Complete gold evidence Hit@5:", len(hits))
print("Hit@5:", round(
    len(hits) / len(verifiable) * 100, 2
) if verifiable else "N/A", "%")

print("\n===== MODEL AGREEMENT =====")
print("NLI and GPT agreement:",
      sum(r["nli_prediction"] == r["gpt_prediction"] for r in rows))
print("NLI and GPT disagreement:",
      sum(r["nli_prediction"] != r["gpt_prediction"] for r in rows))

print("\n===== FAILED CLAIM =====")
try:
    with open("pilot_30_failures.jsonl", encoding="utf-8") as f:
        failures = [json.loads(line) for line in f if line.strip()]
    for item in failures:
        print("ID:", item["id"])
        print("Gold:", item["gold_label"])
        print("Error:", item["error"])
except FileNotFoundError:
    print("No failure log found.")
