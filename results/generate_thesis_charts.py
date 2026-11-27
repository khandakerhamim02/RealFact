import csv
import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

base = Path("results")
fig_dir = base / "figures"
tbl_dir = base / "tables"
fig_dir.mkdir(exist_ok=True)
tbl_dir.mkdir(exist_ok=True)

labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]
short_labels = ["SUPPORTS", "REFUTES", "NEI"]

def load_jsonl(p):
    return [json.loads(line) for line in p.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

def compute_metrics(rows, pred_key):
    matrix = {g: {p: 0 for p in labels} for g in labels}
    correct = 0
    for r in rows:
        g, p = r["gold_label"], r[pred_key]
        matrix[g][p] += 1
        correct += (g == p)
    per_class = {}
    for l in labels:
        tp = matrix[l][l]
        fp = sum(matrix[g][l] for g in labels if g != l)
        fn = sum(matrix[l][p] for p in labels if p != l)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[l] = {"precision": prec * 100, "recall": rec * 100, "f1": f1 * 100}
    acc = correct / len(rows) * 100
    macro_f1 = sum(per_class[l]["f1"] for l in labels) / len(labels)
    return {"accuracy": acc, "macro_f1": macro_f1, "matrix": matrix, "per_class": per_class}

pilot_rows = load_jsonl(base / "pilot_30_fusion_comparison_results.jsonl")
heldout_rows = load_jsonl(base / "heldout_30_v5_results.jsonl")
usage = json.loads((base / "usage.json").read_text(encoding="utf-8-sig"))

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "figure.dpi": 300
})

# --- Figure 1: Held-Out (N=30) System Comparison ---
heldout_systems = [
    ("Rank-1 NLI\n(ML Only)", "ml_prediction"),
    ("Shadow v3\n(Hard NLI Veto)", "v3_shadow_prediction"),
    ("NLI-Informed\nGPT Only", "gpt_prediction"),
    ("TruthGard v5\n(Evidence-Gated)", "v5_prediction"),
]
h_metrics = [(name, compute_metrics(heldout_rows, key)) for name, key in heldout_systems]

x = np.arange(len(h_metrics))
width = 0.34
accs = [m["accuracy"] for _, m in h_metrics]
f1s = [m["macro_f1"] for _, m in h_metrics]

fig, ax = plt.subplots(figsize=(7.5, 4.4))
b1 = ax.bar(x - width/2, accs, width, label="Accuracy (%)", color="#2B5C8F")
b2 = ax.bar(x + width/2, f1s, width, label="Macro-F1 (%)", color="#D97724")
ax.set_ylim(0, 95)
ax.set_ylabel("Score (%)")
ax.set_title("Held-Out Evaluation (N = 30): Baseline vs. TruthGard v5")
ax.set_xticks(x)
ax.set_xticklabels([n for n, _ in h_metrics])
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.legend(frameon=True)
for bar in list(b1) + list(b2):
    h = bar.get_height()
    ax.annotate(f"{h:.2f}%", (bar.get_x() + bar.get_width()/2, h + 1.2),
                ha="center", va="bottom", fontsize=8.5, fontweight="bold")
fig.tight_layout()
fig.savefig(fig_dir / "fig1_heldout_system_comparison.png", dpi=300)
plt.close(fig)

# --- Figure 2: Held-Out Confusion Matrix (TruthGard v5) ---
v5_mat = compute_metrics(heldout_rows, "v5_prediction")["matrix"]
mat_arr = np.array([[v5_mat[g][p] for p in labels] for g in labels])

fig, ax = plt.subplots(figsize=(5.6, 4.6))
im = ax.imshow(mat_arr, cmap="Blues", vmin=0, vmax=10)
ax.set_xticks(np.arange(3))
ax.set_yticks(np.arange(3))
ax.set_xticklabels(short_labels)
ax.set_yticklabels(short_labels)
ax.set_xlabel("Predicted Verdict (TruthGard v5)")
ax.set_ylabel("Gold Standard Label (FEVER)")
ax.set_title("Confusion Matrix — Held-Out Split (N = 30)")
for i in range(3):
    for j in range(3):
        val = mat_arr[i, j]
        color = "white" if val >= 6 else "#1A1A1A"
        ax.text(j, i, f"{val}\n({val*10}%)", ha="center", va="center", color=color, fontweight="bold")
fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
fig.tight_layout()
fig.savefig(fig_dir / "fig2_heldout_v5_confusion_matrix.png", dpi=300)
plt.close(fig)

# --- Figure 3: Per-Class F1 Progression (ML Only -> Shadow v3 -> TruthGard v5) ---
models_f1 = [
    ("Rank-1 NLI Only", compute_metrics(heldout_rows, "ml_prediction")["per_class"], "#7A8B99"),
    ("Shadow v3 (NLI Veto)", compute_metrics(heldout_rows, "v3_shadow_prediction")["per_class"], "#E09F3E"),
    ("TruthGard v5", compute_metrics(heldout_rows, "v5_prediction")["per_class"], "#1F6E8C"),
]
x3 = np.arange(3)
w3 = 0.25
fig, ax = plt.subplots(figsize=(7.5, 4.4))
for idx, (mname, pc, col) in enumerate(models_f1):
    vals = [pc[l]["f1"] for l in labels]
    bars = ax.bar(x3 + (idx - 1)*w3, vals, w3, label=mname, color=col)
    for b in bars:
        h = b.get_height()
        ax.annotate(f"{h:.1f}%", (b.get_x() + b.get_width()/2, h + 1.0),
                    ha="center", va="bottom", fontsize=8)
ax.set_ylim(0, 108)
ax.set_ylabel("F1-Score (%)")
ax.set_title("Per-Class F1 Comparison on Held-Out Split (N = 30)")
ax.set_xticks(x3)
ax.set_xticklabels(labels)
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.legend(frameon=True)
fig.tight_layout()
fig.savefig(fig_dir / "fig3_per_class_f1_comparison.png", dpi=300)
plt.close(fig)

# --- Figure 4: Pilot (N=30) Offline Fusion Ablation ---
pilot_systems = [
    ("ML Only", "ml_prediction"),
    ("Fusion v3\n(NLI Veto)", "v3_prediction"),
    ("Fusion v4\n(60% Gate)", "v4_prediction"),
    ("Fusion v5\n(1-to-1 Gate)", "v5_prediction"),
]
p_metrics = [(name, compute_metrics(pilot_rows, key)) for name, key in pilot_systems]
xp = np.arange(len(p_metrics))
fig, ax = plt.subplots(figsize=(7.2, 4.2))
b1 = ax.bar(xp - width/2, [m["accuracy"] for _, m in p_metrics], width, label="Accuracy (%)", color="#3D7A68")
b2 = ax.bar(xp + width/2, [m["macro_f1"] for _, m in p_metrics], width, label="Macro-F1 (%)", color="#8C564B")
ax.set_ylim(0, 85)
ax.set_ylabel("Score (%)")
ax.set_title("Pilot Offline Ablation (N = 30): Impact of Removing NLI Hard Veto")
ax.set_xticks(xp)
ax.set_xticklabels([n for n, _ in p_metrics])
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.legend(frameon=True)
for bar in list(b1) + list(b2):
    h = bar.get_height()
    ax.annotate(f"{h:.2f}%", (bar.get_x() + bar.get_width()/2, h + 1.0),
                ha="center", va="bottom", fontsize=8.5, fontweight="bold")
fig.tight_layout()
fig.savefig(fig_dir / "fig4_pilot_fusion_ablation.png", dpi=300)
plt.close(fig)

# --- Export Summary CSV Tables ---
with (tbl_dir / "table1_heldout_metrics.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["System", "Accuracy_Pct", "Macro_F1_Pct", "SUPPORTS_F1", "REFUTES_F1", "NEI_F1"])
    for name, key in heldout_systems:
        m = compute_metrics(heldout_rows, key)
        w.writerow([
            name.replace("\n", " "),
            f"{m['accuracy']:.2f}",
            f"{m['macro_f1']:.2f}",
            f"{m['per_class']['SUPPORTS']['f1']:.2f}",
            f"{m['per_class']['REFUTES']['f1']:.2f}",
            f"{m['per_class']['NOT ENOUGH INFO']['f1']:.2f}",
        ])

with (tbl_dir / "table2_cost_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Total_Requests", "Prompt_Tokens", "Completion_Tokens", "Total_Cost_USD", "Heldout_30_Cost_USD"])
    heldout_cost = sum(r.get("estimated_cost_usd", 0) for r in heldout_rows)
    w.writerow([
        usage.get("requests"),
        usage.get("promptTokens"),
        usage.get("completionTokens"),
        f"{usage.get('totalCostUsd', 0):.6f}",
        f"{heldout_cost:.6f}",
    ])

print("Generated 4 figures in results/figures/ and 2 CSV tables in results/tables/.")
