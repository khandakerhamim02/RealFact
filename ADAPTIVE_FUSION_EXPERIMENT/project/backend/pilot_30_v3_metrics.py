import json
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

RESULT_PATH = "pilot_30_v3_results.jsonl"
SOURCE_PATH = "../python_service/fever_rank1_evaluation_300.jsonl"

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

with open(RESULT_PATH, encoding="utf-8") as f:
    results = [json.loads(line) for line in f if line.strip()]

with open(SOURCE_PATH, encoding="utf-8") as f:
    sources = [json.loads(line) for line in f if line.strip()]

source_by_id = {str(r["id"]): r for r in sources}

if len(results) != 30:
    raise ValueError(f"Expected 30 results, found {len(results)}")

if len({str(r["id"]) for r in results}) != 30:
    raise ValueError("Duplicate claim IDs found in V3 results")

gold = []
nli_predictions = []
gpt_predictions = []
v3_predictions = []

print("===== V3 DATASET SUMMARY =====")
print("Successful claims:", len(results))

for label in labels:
    count = sum(r["gold_label"] == label for r in results)
    print(f"{label}: {count}")

for r in results:
    source = source_by_id.get(str(r["id"]))

    if source is None:
        raise ValueError(f"Missing source claim: {r['id']}")

    if source["gold_label"] != r["gold_label"]:
        raise ValueError(f"Gold label mismatch: {r['id']}")

    gold.append(r["gold_label"])
    nli_predictions.append(source["api_response"]["ml"]["predictedLabel"])
    gpt_predictions.append(r["gpt_prediction"])
    v3_predictions.append(r["v3_prediction"])

methods = [
    ("NLI Only", nli_predictions),
    ("GPT Only", gpt_predictions),
    ("Fusion V3", v3_predictions)
]

for method, predictions in methods:
    print(f"\n===== {method} =====")
    print("Accuracy:", round(accuracy_score(gold, predictions) * 100, 2), "%")
    print("Macro-F1:", round(
        f1_score(gold, predictions, labels=labels,
                 average="macro", zero_division=0) * 100, 2
    ), "%")

    print(classification_report(
        gold, predictions, labels=labels,
        zero_division=0, digits=4
    ))

    print("Confusion Matrix (rows=Gold, columns=Predicted):")
    print(confusion_matrix(gold, predictions, labels=labels))

print("\n===== RETRIEVAL ANALYSIS =====")

verifiable = [
    source_by_id[str(r["id"])]
    for r in results
    if r["gold_label"] in ["SUPPORTS", "REFUTES"]
]

hits = []

for source in verifiable:
    groups = source.get("gold_evidence") or []
    retrieved = {
        (e.get("page_id"), str(e.get("sentence_id")))
        for e in source.get("api_response", {}).get("evidence", [])
    }

    hit = any(
        all((item[2], str(item[3])) in retrieved for item in group)
        for group in groups if group
    )

    if hit:
        hits.append(source)

print("Verifiable claims:", len(verifiable))
print("Complete gold evidence Hit@5:", len(hits))
print("Hit@5:", round(len(hits) / len(verifiable) * 100, 2)
      if verifiable else "N/A", "%")

print("\n===== MODEL AGREEMENT =====")
print("NLI and GPT agreement:",
      sum(a == b for a, b in zip(nli_predictions, gpt_predictions)))
print("NLI and GPT disagreement:",
      sum(a != b for a, b in zip(nli_predictions, gpt_predictions)))
print("GPT and V3 agreement:",
      sum(a == b for a, b in zip(gpt_predictions, v3_predictions)))
print("GPT and V3 disagreement:",
      sum(a != b for a, b in zip(gpt_predictions, v3_predictions)))

print("\n===== EVIDENCE ASSESSMENTS =====")
print("Total assessments:",
      sum(len(r.get("evidence_assessments", [])) for r in results))
print("Claims with exactly 5 assessments:",
      sum(len(r.get("evidence_assessments", [])) == 5 for r in results))

print("\n===== EVALUATION COMPLETE =====")
