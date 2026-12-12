from pathlib import Path

import pandas as pd

from sklearn.model_selection import StratifiedKFold
from sklearn.model_selection import cross_validate

from xgboost import XGBClassifier


# --------------------------------------------------
# 1. Load dataset
# --------------------------------------------------

data_path = Path("data/processed/logon_features.csv")

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Shape:", df.shape)


# --------------------------------------------------
# 2. Select features
# --------------------------------------------------

feature_columns = [
    "year",
    "month",
    "day",
    "hour",
    "minute",
    "day_of_week",
    "minutes_since_previous_event",
    "pc_changed",
    "daily_logon_count",
]

X = df[feature_columns]

y = df["label"]


# --------------------------------------------------
# 3. Calculate class weight
# --------------------------------------------------

negative = (y == 0).sum()
positive = (y == 1).sum()

scale_pos_weight = negative / positive

print("Scale Pos Weight:", scale_pos_weight)


# --------------------------------------------------
# 4. Build XGBoost
# --------------------------------------------------

model = XGBClassifier(
    n_estimators=250,
    max_depth=6,
    learning_rate=0.08,
    subsample=0.8,
    colsample_bytree=0.8,
    objective="binary:logistic",
    eval_metric="logloss",
    scale_pos_weight=scale_pos_weight,
    random_state=42,
    n_jobs=-1,
)


# --------------------------------------------------
# 5. Cross Validation
# --------------------------------------------------

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_validate(
    model,
    X,
    y,
    cv=cv,
    scoring=[
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
    ],
    n_jobs=-1,
)


# --------------------------------------------------
# 6. Display Fold Results
# --------------------------------------------------

print("\nAccuracy:")
print(scores["test_accuracy"])

print("\nPrecision:")
print(scores["test_precision"])

print("\nRecall:")
print(scores["test_recall"])

print("\nF1:")
print(scores["test_f1"])

print("\nROC AUC:")
print(scores["test_roc_auc"])


# --------------------------------------------------
# 7. Mean Results
# --------------------------------------------------

results = pd.DataFrame({
    "Metric": [
        "Accuracy",
        "Precision",
        "Recall",
        "F1",
        "ROC_AUC",
    ],
    "Mean": [
        scores["test_accuracy"].mean(),
        scores["test_precision"].mean(),
        scores["test_recall"].mean(),
        scores["test_f1"].mean(),
        scores["test_roc_auc"].mean(),
    ],
    "Std": [
        scores["test_accuracy"].std(),
        scores["test_precision"].std(),
        scores["test_recall"].std(),
        scores["test_f1"].std(),
        scores["test_roc_auc"].std(),
    ],
})

print("\n===========================")
print("Cross Validation Summary")
print("===========================")

print(results)

results.to_csv(
    "reports/logon_xgboost_cross_validation.csv",
    index=False,
)

print("\nCross-validation report saved in:")
print("reports/logon_xgboost_cross_validation.csv")