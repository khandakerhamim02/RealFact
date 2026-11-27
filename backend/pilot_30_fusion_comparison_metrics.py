import json
from pathlib import Path

path = Path("pilot_30_fusion_comparison_results.jsonl")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

def evaluate(field):
    matrix = {g: {p: 0 for p in labels} for g in labels}
    correct = 0

    for row in rows:
        gold = row["gold_label"]
        pred = row[field]
        if gold not in labels or pred not in labels:
            raise ValueError(f"Unexpected label: gold={gold}, pred={pred}")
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

if len(rows) != 30:
    raise ValueError(f"Expected 30 rows, found {len(rows)}")

print("Total claims:", len(rows))
print("Class distribution:", {l: sum(r["gold_label"] == l for r in rows) for l in labels})

for field in ["ml_prediction", "gpt_prediction", "v3_prediction", "v4_prediction", "v5_prediction"]:
    evaluate(field)

diffs = [r for r in rows if r["v3_prediction"] != r["v5_prediction"]]
print(f"\n=== Claims where v5 differs from v3 ({len(diffs)} claims) ===")
for r in diffs:
    print(f"- ID {r['id']} | Gold: {r['gold_label']} | ML: {r['ml_prediction']} | GPT: {r['gpt_prediction']} | v3: {r['v3_prediction']} -> v5: {r['v5_prediction']} ({r['v5_reason']})")
