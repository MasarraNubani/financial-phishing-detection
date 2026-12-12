
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "url"))

from url_feature_extractor import FEATURE_NAMES

model = joblib.load(ROOT / "models/url_only/url_only_xgboost.joblib")
df = pd.read_csv(ROOT / "data/processed/url_only/validation.csv")

X = df[FEATURE_NAMES]
y = (df["label"] == 0).astype(int)

probabilities = model.predict_proba(X)[:, 1]

thresholds = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]

print("Threshold | Precision | Recall | F1 | FP | FN")
print("-" * 62)

for threshold in thresholds:
    predictions = (probabilities >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y, predictions, labels=[0, 1]
    ).ravel()

    precision = precision_score(y, predictions, zero_division=0)
    recall = recall_score(y, predictions, zero_division=0)
    f1 = f1_score(y, predictions, zero_division=0)

    print(
        f"{threshold:9.2f} | "
        f"{precision:9.4f} | "
        f"{recall:6.4f} | "
        f"{f1:6.4f} | "
        f"{fp:2d} | {fn:3d}"
    )
