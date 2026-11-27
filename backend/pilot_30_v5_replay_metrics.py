import json
from pathlib import Path

v3_path = Path("pilot_30_v3_replay_results.jsonl")
v4_path = Path("pilot_30_v4_replay_results.jsonl")
v5_path = Path("pilot_30_v5_replay_results.jsonl")

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]

v3_rows = load_jsonl(v3_path)
v4_rows = load_jsonl(v4_path)
v5_rows = load_jsonl(v5_path)

if any(len(rows) != 30 for rows in [v3_rows, v4_rows, v5_rows]):
    raise ValueError("V3, V4 and V5 must each contain exactly 30 records.")

datasets = {
    "V3": v3_rows,
    "V4": v4_rows,
    "V5": v5_rows
}

by_id = {
    name: {str(row["id"]): row for row in rows}
    for name, rows in datasets.items()
}

if any(len(index) != 30 for index in by_id.values()):
    raise ValueError("Duplicate IDs detected.")

if not (
    set(by_id["V3"]) == set(by_id["V4"]) == set(by_id["V5"])
):
    raise ValueError("V3, V4 and V5 IDs do not match.")

for id in by_id["V3"]:
    golds = {
        by_id[name][id]["gold_label"]
        for name in datasets
    }
    if len(golds) != 1:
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

print("Total claims: 30 per method")
print("Matched IDs: 30/30")
print("Gold labels: verified")

results = {}
results["ML"] = evaluate(v5_rows, "ml_prediction", "ML BASELINE")
results["GPT"] = evaluate(v5_rows, "gpt_prediction", "GPT ONLY")
results["V3"] = evaluate(v3_rows, "replay_v3_prediction", "V3 FUSION")
results["V4"] = evaluate(v4_rows, "replay_v4_prediction", "V4 FUSION")
results["V5"] = evaluate(v5_rows, "replay_v5_prediction", "V5 FUSION")

print("\n===== FINAL COMPARISON =====")
print(f"{'Method':12} {'Accuracy':12} {'Macro-F1':12}")

for name, (accuracy, macro_f1) in results.items():
    print(f"{name:12} {accuracy:10.2f}% {macro_f1:10.2f}%")

print("\n===== V5 IMPROVEMENT =====")
for baseline in ["ML", "GPT", "V3", "V4"]:
    print(f"\nV5 vs {baseline}:")
    print(f"Accuracy change: {results['V5'][0] - results[baseline][0]:+.2f} percentage points")
    print(f"Macro-F1 change: {results['V5'][1] - results[baseline][1]:+.2f} percentage points")
