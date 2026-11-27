import pandas as pd
from pathlib import Path
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix
)

BASE = Path(__file__).resolve().parent

claims = pd.read_csv(BASE / "fever_oracle_v2_claim_results.csv")
confidence = pd.read_csv(BASE / "fever_oracle_confidence_selected.csv")

# Match predictions by claim ID
df = claims.merge(
    confidence[["id", "predicted_label"]],
    on="id",
    how="inner",
    validate="one_to_one"
)

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]

methods = {
    "Rank1": "rank1_prediction",
    "V1 Mean Probability": "mean_probability_prediction",
    "V2 Confidence Selection": "predicted_label"
}

print("\n===== FULL 3-CLASS ORACLE COMPARISON =====")
print("Matched claims:", len(df))

summary = []

for method, column in methods.items():
    y_true = df["gold_label"]
    y_pred = df[column]

    accuracy = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(
        y_true, y_pred,
        labels=labels,
        average="macro",
        zero_division=0
    )

    summary.append({
        "Method": method,
        "Accuracy": accuracy,
        "Macro_F1": macro_f1
    })

    print(f"\n===== {method} =====")
    print("Accuracy:", round(accuracy * 100, 2), "%")
    print("Macro-F1:", round(macro_f1 * 100, 2), "%")

    print("\nClassification Report:")
    print(classification_report(
        y_true, y_pred,
        labels=labels,
        zero_division=0,
        digits=4
    ))

    print("Confusion Matrix (rows=Gold, columns=Predicted):")
    print(confusion_matrix(y_true, y_pred, labels=labels))

result = pd.DataFrame(summary)
result.to_csv(BASE / "fever_oracle_full_3class_comparison.csv", index=False)

print("\n===== SUMMARY =====")
print(result.to_string(index=False))
print("\nSaved: fever_oracle_full_3class_comparison.csv")
