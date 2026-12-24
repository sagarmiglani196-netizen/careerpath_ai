"""Evaluate the trained Random Forest model and optionally save a Confusion Matrix PNG."""

import json
from pathlib import Path
import sys
import joblib
from sklearn.metrics import classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"


def main():
    eval_path = ARTIFACTS_DIR / "test_eval.pkl"
    le_path = ARTIFACTS_DIR / "label_encoder.pkl"
    if not eval_path.exists() or not le_path.exists():
        raise FileNotFoundError("Artifacts not found. Run `python ml/train_model.py` first.")

    eval_data = joblib.load(eval_path)
    label_encoder = joblib.load(le_path)
    y_test, y_pred = eval_data["y_test"], eval_data["y_pred"]

    print("Classification Report:\n")
    print(classification_report(y_test, y_pred, target_names=label_encoder.classes_, digits=3))

    metrics_path = ARTIFACTS_DIR / "metrics.json"
    if metrics_path.exists():
        print("Summary Metrics:", json.dumps(json.loads(metrics_path.read_text(encoding="utf-8")), indent=2))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        cm = confusion_matrix(y_test, y_pred)
        fig, ax = plt.subplots(figsize=(10, 8))
        im = ax.imshow(cm, cmap="Blues")
        fig.colorbar(im, ax=ax)

        labels = [lbl.replace(" (Entry)", "").replace(" (Junior)", "") for lbl in label_encoder.classes_]
        ax.set_xticks(range(len(labels)))
        ax.set_yticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
        ax.set_yticklabels(labels, fontsize=8)
        ax.set_xlabel("Predicted Role")
        ax.set_ylabel("True Role")
        ax.set_title("CareerPath AI — Random Forest Confusion Matrix")

        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                if cm[i, j] > 0:
                    ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=7,
                            color="white" if cm[i, j] > cm.max() / 2 else "black")

        fig.tight_layout()
        out_png = ARTIFACTS_DIR / "confusion_matrix.png"
        fig.savefig(out_png, dpi=150)
        plt.close(fig)
        print(f"\nSaved confusion matrix chart to: {out_png}")
    except ImportError:
        print("\nmatplotlib not installed — skipping confusion_matrix.png export.")


if __name__ == "__main__":
    main()
