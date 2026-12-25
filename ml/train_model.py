"""Train Random Forest Classifier + TF-IDF Cosine Similarity artifacts for CareerPath AI."""

import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml.catalog import CAREERS, SKILLS

CLEAN_PATH = ROOT / "ml" / "data" / "cleaned_career_dataset.csv"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"


def encode_features(df: pd.DataFrame, skill_columns: list[str], domain_columns: list[str], exp_columns: list[str]):
    rows = []
    for _, row in df.iterrows():
        owned = {s.strip().lower() for s in str(row["skills"]).split(",") if s.strip()}
        vec = [1.0 if col.lower() in owned else 0.0 for col in skill_columns]
        dom = str(row["preferred_domain"]).strip().lower()
        vec.extend(1.0 if d.lower() == dom else 0.0 for d in domain_columns)
        exp = str(row["experience_level"]).strip().lower()
        vec.extend(1.0 if e.lower() == exp else 0.0 for e in exp_columns)
        rows.append(vec)
    return np.array(rows, dtype=np.float32)


def main():
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"{CLEAN_PATH} not found. Run `python ml/prepare_dataset.py` first.")

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(CLEAN_PATH)

    skill_columns = [s[0] for s in SKILLS]
    domain_columns = sorted({c["domain"] for c in CAREERS})
    exp_columns = ["fresher", "internship", "junior"]

    X = encode_features(df, skill_columns, domain_columns, exp_columns)
    label_encoder = LabelEncoder()
    y = label_encoder.fit_transform(df["career_role"])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    candidates = {
        "Decision Tree": DecisionTreeClassifier(random_state=42),
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest": RandomForestClassifier(
            n_estimators=100, max_depth=18, min_samples_leaf=2, random_state=42, n_jobs=-1
        ),
    }

    comparison = {}
    for name, clf in candidates.items():
        cv_scores = cross_val_score(clf, X_train, y_train, cv=5, scoring="accuracy")
        comparison[name] = {
            "cv_mean_accuracy": round(float(cv_scores.mean()), 4),
            "cv_std": round(float(cv_scores.std()), 4),
        }
        print(f"5-fold CV [{name:20s}]: {cv_scores.mean():.4f} (+/- {cv_scores.std():.4f})")

    rf_model = candidates["Random Forest"]
    rf_model.fit(X_train, y_train)
    y_pred = rf_model.predict(X_test)

    metrics = {
        "model": "RandomForestClassifier",
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "num_classes": int(len(label_encoder.classes_)),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_test, y_pred, average="macro")), 4),
        "recall_macro": round(float(recall_score(y_test, y_pred, average="macro")), 4),
        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro")), 4),
        "model_comparison_cv": comparison,
    }

    career_titles = [c["title"] for c in CAREERS]
    career_docs = [
        f"{c['title']} {c['domain']} {c['description']} {c['keywords']} " + " ".join(s[0] for s in c["skills"])
        for c in CAREERS
    ]
    tfidf_vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    career_tfidf_matrix = tfidf_vectorizer.fit_transform(career_docs)

    joblib.dump(rf_model, ARTIFACTS_DIR / "rf_model.pkl", compress=3)
    joblib.dump(label_encoder, ARTIFACTS_DIR / "label_encoder.pkl")
    joblib.dump(tfidf_vectorizer, ARTIFACTS_DIR / "tfidf_vectorizer.pkl")
    joblib.dump(career_tfidf_matrix, ARTIFACTS_DIR / "career_tfidf_matrix.pkl")
    (ARTIFACTS_DIR / "feature_meta.json").write_text(
        json.dumps(
            {
                "skill_columns": skill_columns,
                "domain_columns": domain_columns,
                "experience_columns": exp_columns,
                "career_titles": career_titles,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (ARTIFACTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    joblib.dump({"X_test": X_test, "y_test": y_test, "y_pred": y_pred}, ARTIFACTS_DIR / "test_eval.pkl")

    print("\nTest Set Evaluation (Random Forest):")
    print(f"  Accuracy : {metrics['accuracy']:.4f}")
    print(f"  Precision: {metrics['precision_macro']:.4f}")
    print(f"  Recall   : {metrics['recall_macro']:.4f}")
    print(f"  F1-score : {metrics['f1_macro']:.4f}")
    print(f"\nArtifacts saved to {ARTIFACTS_DIR}")


if __name__ == "__main__":
    main()
