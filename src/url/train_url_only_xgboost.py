
from pathlib import Path
import sys
import json

import joblib
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    confusion_matrix,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "url"))

from url_feature_extractor import FEATURE_NAMES

DATA_DIR = PROJECT_ROOT / "data/processed/url_only"
MODEL_DIR = PROJECT_ROOT / "models/url_only"
REPORT_DIR = PROJECT_ROOT / "reports/url_only"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

train = pd.read_csv(DATA_DIR / "train.csv")
validation = pd.read_csv(DATA_DIR / "validation.csv")

X_train = train[FEATURE_NAMES]
X_val = validation[FEATURE_NAMES]

# Original dataset: 0 = phishing, 1 = legitimate.
# For our classifier: 1 = phishing, 0 = legitimate.
y_train = (train["label"] == 0).astype(int)
y_val = (validation["label"] == 0).astype(int)

model = XGBClassifier(
    n_estimators=700,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.85,
    colsample_bytree=0.9,
    objective="binary:logistic",
    eval_metric="aucpr",
    tree_method="hist",
    random_state=42,
    n_jobs=4,
    early_stopping_rounds=35,
)

print("Training URL-Only XGBoost...")

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=False,
)

probabilities = model.predict_proba(X_val)[:, 1]
predictions = (probabilities >= 0.5).astype(int)

results = {
    "model": "URL-Only XGBoost",
    "feature_count": len(FEATURE_NAMES),
    "train_rows": len(train),
    "validation_rows": len(validation),
    "best_iteration": int(model.best_iteration),
    "threshold": 0.5,
    "accuracy": float(accuracy_score(y_val, predictions)),
    "phishing_precision": float(precision_score(y_val, predictions, zero_division=0)),
    "phishing_recall": float(recall_score(y_val, predictions, zero_division=0)),
    "phishing_f1": float(f1_score(y_val, predictions, zero_division=0)),
    "phishing_pr_auc": float(average_precision_score(y_val, probabilities)),
    "confusion_matrix": confusion_matrix(y_val, predictions).tolist(),
}

joblib.dump(model, MODEL_DIR / "url_only_xgboost.joblib")
joblib.dump(FEATURE_NAMES, MODEL_DIR / "feature_names.joblib")

with open(REPORT_DIR / "validation_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=4)

print("\nTRAINING COMPLETED")
print(json.dumps(results, indent=4))
print("\nModel saved:", MODEL_DIR / "url_only_xgboost.joblib")
