import json
from pathlib import Path

path = Path("heldout_30_v5_results.jsonl")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

def evaluate(field):
    matrix = {g: {p: 0 for p in labels} for g in labels}
    correct = 0

    for row in rows:
        gold = row["gold_label"]
        pred = row[field]
        matrix[gold][pred] += 1
        correct += gold == pred

    f1_scores = []
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[g][label] for g in labels if g != label)
        fn = sum(matrix[label][p] for p in labels if p != label)
        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        f1_scores.append(f1)

    print(f"\n=== {field} ===")
    print(f"Accuracy: {correct / len(rows) * 100:.2f}% ({correct}/{len(rows)})")
    print(f"Macro-F1: {sum(f1_scores) / len(f1_scores) * 100:.2f}%")
    print("Confusion matrix (rows=gold, columns=predicted):")
    print("                   " + " | ".join(labels))
    for gold in labels:
        print(f"{gold:18} " + " | ".join(f"{matrix[gold][p]:^15}" for p in labels))

print("Total held-out claims:", len(rows))
print("Total API cost on this split: $", round(sum(r["estimated_cost_usd"] for r in rows), 6))

for field in ["ml_prediction", "gpt_prediction", "v3_shadow_prediction", "v5_prediction"]:
    evaluate(field)
