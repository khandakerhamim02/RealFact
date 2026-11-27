import json
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report

path = "pilot_5_results.jsonl"

with open(path, encoding="utf-8") as f:
    rows = [json.loads(line) for line in f if line.strip()]

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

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
        f1_score(gold, pred, labels=labels, average="macro", zero_division=0) * 100, 2
    ), "%")
    print(classification_report(
        gold, pred, labels=labels, zero_division=0, digits=4
    ))
    print("Confusion Matrix:")
    print(confusion_matrix(gold, pred, labels=labels))

print("\nTotal claims:", len(rows))
