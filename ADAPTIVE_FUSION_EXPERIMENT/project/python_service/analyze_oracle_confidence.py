import pandas as pd
from pathlib import Path
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score
)

BASE = Path(__file__).resolve().parent
INPUT = BASE / "fever_oracle_v2_group_results.csv"

df = pd.read_csv(INPUT)

prob_cols = [
    "refutes_probability",
    "supports_probability",
    "nei_probability"
]

required = ["id", "gold_label", "predicted_label"] + prob_cols
missing = [c for c in required if c not in df.columns]

if missing:
    raise ValueError(f"Missing columns: {missing}")

# Confidence = highest predicted class probability
df["confidence"] = df[prob_cols].max(axis=1)

# Margin = difference between highest and second-highest probability
sorted_probs = df[prob_cols].apply(
    lambda row: sorted(row, reverse=True), axis=1
)
df["margin"] = sorted_probs.apply(lambda x: x[0] - x[1])

# Select highest-confidence evidence group for each claim
selected = (
    df.assign(original_order=range(len(df)))
      .sort_values(
          ["id", "confidence", "original_order"],
          ascending=[True, False, True]
      )
      .drop_duplicates(subset="id")
)

labels = ["SUPPORTS", "REFUTES"]

y_true = selected["gold_label"]
y_pred = selected["predicted_label"]

print("\n===== CONFIDENCE-BASED ORACLE SELECTION =====")
print("Total claims:", len(selected))
print("Accuracy:", round(accuracy_score(y_true, y_pred) * 100, 2), "%")
print("Macro F1:", round(
    f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0) * 100,
    2
), "%")

print("\nClassification Report:")
print(classification_report(
    y_true, y_pred,
    labels=labels,
    zero_division=0,
    digits=4
))

print("Confusion Matrix (rows=Gold, columns=Predicted):")
print(confusion_matrix(y_true, y_pred, labels=labels))

output = BASE / "fever_oracle_confidence_selected.csv"
selected.to_csv(output, index=False)

print("\nSaved:", output.name)
