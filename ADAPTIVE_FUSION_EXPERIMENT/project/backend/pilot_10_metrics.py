import json
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report

with open("pilot_10_results.jsonl", encoding="utf-8-sig") as f:
    rows = [json.loads(line) for line in f if line.strip()]

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]
gold = [r["gold_label"] for r in rows]

print("Successful claims:", len(rows))

for name, key in [
    ("ML-only", "nli_prediction"),
    ("GPT-only", "gpt_prediction"),
    ("Fusion V2", "fusion_prediction")
]:
    pred = [r[key] for r in rows]
    print(f"\n===== {name} =====")
    print("Accuracy:", round(accuracy_score(gold, pred) * 100, 2), "%")
    print("Macro-F1:", round(f1_score(gold, pred, labels=labels, average="macro", zero_division=0) * 100, 2), "%")
    print("Confusion Matrix:")
    print(confusion_matrix(gold, pred, labels=labels))
    print(classification_report(gold, pred, labels=labels, zero_division=0))
