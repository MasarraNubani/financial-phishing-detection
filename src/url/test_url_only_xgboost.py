
from pathlib import Path
import sys
import json

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    confusion_matrix,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "url"))

from url_feature_extractor import FEATURE_NAMES

THRESHOLD = 0.60

model = joblib.load(
    ROOT / "models/url_only/url_only_xgboost.joblib"
)

test = pd.read_csv(
    ROOT / "data/processed/url_only/test.csv"
)

X_test = test[FEATURE_NAMES]

# 1 = phishing, 0 = legitimate
y_test = (test["label"] == 0).astype(int)

probabilities = model.predict_proba(X_test)[:, 1]
predictions = (probabilities >= THRESHOLD).astype(int)

tn, fp, fn, tp = confusion_matrix(
    y_test, predictions, labels=[0, 1]
).ravel()

results = {
    "dataset": "PhiUSIIL",
    "split": "hostname-grouped held-out test",
    "test_rows": len(test),
    "threshold": THRESHOLD,
    "accuracy": float(accuracy_score(y_test, predictions)),
    "phishing_precision": float(
        precision_score(y_test, predictions, zero_division=0)
    ),
    "phishing_recall": float(
        recall_score(y_test, predictions, zero_division=0)
    ),
    "phishing_f1": float(
        f1_score(y_test, predictions, zero_division=0)
    ),
    "phishing_pr_auc": float(
        average_precision_score(y_test, probabilities)
    ),
    "true_negative": int(tn),
    "false_positive": int(fp),
    "false_negative": int(fn),
    "true_positive": int(tp),
}

report_dir = ROOT / "reports/url_only"
report_dir.mkdir(parents=True, exist_ok=True)

with open(
    report_dir / "test_results.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(results, f, indent=4)

print("\nFINAL TEST RESULTS")
print(json.dumps(results, indent=4))

print("\nSaved:", report_dir / "test_results.json")
