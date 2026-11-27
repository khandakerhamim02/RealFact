import json
from pathlib import Path

v4_path = Path("pilot_30_v4_replay_results.jsonl")
v3_path = Path("pilot_30_v3_replay_results.jsonl")

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]

v4_rows = load_jsonl(v4_path)
v3_rows = load_jsonl(v3_path)

if len(v4_rows) != 30 or len(v3_rows) != 30:
    raise ValueError("Both V3 and V4 must contain exactly 30 records.")

v3_by_id = {str(r["id"]): r for r in v3_rows}
v4_by_id = {str(r["id"]): r for r in v4_rows}

if len(v3_by_id) != 30 or len(v4_by_id) != 30:
    raise ValueError("Duplicate IDs detected.")

if set(v3_by_id) != set(v4_by_id):
    raise ValueError("V3 and V4 IDs do not match.")

for id, row in v4_by_id.items():
    if row["gold_label"] != v3_by_id[id]["gold_label"]:
        raise ValueError(f"Gold label mismatch for ID {id}")

def evaluate(rows, field, title):
    matrix = {g: {p: 0 for p in labels} for g in labels}
    correct = 0

    for row in rows:
        gold = row["gold_label"]
        pred = row[field]

        if gold not in labels or pred not in labels:
            raise ValueError(f"Unexpected label: {gold}, {pred}")

        matrix[gold][pred] += 1
        correct += gold == pred

    f1_scores = []

    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[g][label] for g in labels if g != label)
        fn = sum(matrix[label][p] for p in labels if p != label)

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )
        f1_scores.append(f1)

    accuracy = correct / len(rows) * 100
    macro_f1 = sum(f1_scores) / len(f1_scores) * 100

    print(f"\n===== {title} =====")
    print(f"Accuracy: {accuracy:.2f}%")
    print(f"Macro-F1: {macro_f1:.2f}%")
    print("Confusion matrix (rows=gold, columns=predicted):")
    print("                 " + " | ".join(labels))

    for gold in labels:
        print(f"{gold:18} " + " | ".join(
            str(matrix[gold][p]) for p in labels
        ))

    return accuracy, macro_f1

print("Total V3 claims:", len(v3_rows))
print("Total V4 claims:", len(v4_rows))
print("Matched IDs: 30/30")
print("Gold labels: verified")

results = {}

results["ML"] = evaluate(v4_rows, "ml_prediction", "ML BASELINE")
results["GPT"] = evaluate(v4_rows, "gpt_prediction", "GPT ONLY")
results["V3"] = evaluate(v3_rows, "replay_v3_prediction", "V3 FUSION")
results["V4"] = evaluate(v4_rows, "replay_v4_prediction", "V4 FUSION")

print("\n===== FINAL COMPARISON =====")
print(f"{'Method':12} {'Accuracy':12} {'Macro-F1':12}")

for name, (accuracy, macro_f1) in results.items():
    print(f"{name:12} {accuracy:10.2f}% {macro_f1:10.2f}%")

print("\nV4 vs V3:")
print(f"Accuracy change: {results['V4'][0] - results['V3'][0]:+.2f} percentage points")
print(f"Macro-F1 change: {results['V4'][1] - results['V3'][1]:+.2f} percentage points")
