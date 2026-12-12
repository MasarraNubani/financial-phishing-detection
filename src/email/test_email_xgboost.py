
from pathlib import Path
import joblib
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
    average_precision_score,
)

BASE_DIR = Path(__file__).resolve().parents[2]

TEST_FILE = BASE_DIR / "data/processed/email_grouped_splits/test.csv"
MODEL_DIR = BASE_DIR / "models/email_grouped"

model = joblib.load(MODEL_DIR / "email_xgboost_model.joblib")
vectorizer = joblib.load(MODEL_DIR / "email_tfidf_vectorizer.joblib")

test_df = pd.read_csv(TEST_FILE)

X_text = test_df["Email Text"].fillna("").astype(str)
y_true = test_df["label"]

X_test = vectorizer.transform(X_text)

y_pred = model.predict(X_test)
y_prob = model.predict_proba(X_test)[:, 1]

print("=" * 50)
print("FINAL TEST RESULTS")
print("=" * 50)

print("Accuracy:", accuracy_score(y_true, y_pred))
print("Precision:", precision_score(y_true, y_pred))
print("Recall:", recall_score(y_true, y_pred))
print("F1 Score:", f1_score(y_true, y_pred))
print("PR-AUC:", average_precision_score(y_true, y_prob))

print("\nConfusion Matrix:")
print(confusion_matrix(y_true, y_pred))

print("\nClassification Report:")
print(classification_report(y_true, y_pred))

print("=" * 50)

from sklearn.metrics import confusion_matrix
import json

REPORT_DIR = BASE_DIR / "reports" / "email"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

tn, fp, fn, tp = confusion_matrix(
    y_true, y_pred
).ravel()

report = {
    "model": "XGBoost + TF-IDF",
    "dataset": "Phishing_Email.csv",
    "split_method": "Group-Based Splitting",
    "test_samples": len(y_true),
    "accuracy": float(accuracy_score(y_true, y_pred)),
    "precision": float(precision_score(y_true, y_pred)),
    "recall": float(recall_score(y_true, y_pred)),
    "f1_score": float(f1_score(y_true, y_pred)),
    "pr_auc": float(average_precision_score(y_true, y_prob)),
    "confusion_matrix": {
        "TN": int(tn),
        "FP": int(fp),
        "FN": int(fn),
        "TP": int(tp)
    },
    "limitations": [
        "Some near-duplicate emails remain across splits.",
        "Dataset phishing labels may include spam emails.",
        "Financial phishing performance requires separate validation."
    ]
}

output_file = REPORT_DIR / "email_xgboost_results.json"

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=4)

print("Report saved to:", output_file)
