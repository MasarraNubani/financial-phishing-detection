from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold
from xgboost import XGBClassifier


# -----------------------------
# 1. Load dataset
# -----------------------------

data_path = Path(
    "data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv"
)

if not data_path.exists():
    raise FileNotFoundError(
        f"Dataset not found: {data_path.resolve()}"
    )

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Original shape:", df.shape)


# -----------------------------
# 2. Remove selected columns
# -----------------------------

columns_to_drop = [
    "FILENAME",
    "URL",
    "Domain",
    "TLD",
    "Title",
    "URLSimilarityIndex",
    "NoOfExternalRef",
]

df = df.drop(columns=columns_to_drop)

X = df.drop(columns=["label"])
y = df["label"]

print("Features shape:", X.shape)
print("Target shape:", y.shape)


# -----------------------------
# 3. Create 5-fold validation
# -----------------------------

skf = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

fold_results = []


# -----------------------------
# 4. Train and evaluate each fold
# -----------------------------

for fold_number, (train_index, test_index) in enumerate(
    skf.split(X, y),
    start=1,
):
    print(f"\nTraining fold {fold_number}/5...")

    X_train = X.iloc[train_index]
    X_test = X.iloc[test_index]

    y_train = y.iloc[train_index]
    y_test = y.iloc[test_index]

    model = XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    fold_accuracy = accuracy_score(
        y_test,
        y_pred,
    )

    phishing_precision = precision_score(
        y_test,
        y_pred,
        pos_label=0,
        zero_division=0,
    )

    phishing_recall = recall_score(
        y_test,
        y_pred,
        pos_label=0,
        zero_division=0,
    )

    phishing_f1 = f1_score(
        y_test,
        y_pred,
        pos_label=0,
        zero_division=0,
    )

    fold_results.append(
        {
            "fold": fold_number,
            "accuracy": fold_accuracy,
            "phishing_precision": phishing_precision,
            "phishing_recall": phishing_recall,
            "phishing_f1": phishing_f1,
        }
    )

    print("Accuracy:", fold_accuracy)
    print("Phishing Precision:", phishing_precision)
    print("Phishing Recall:", phishing_recall)
    print("Phishing F1:", phishing_f1)


# -----------------------------
# 5. Summarize results
# -----------------------------

results_df = pd.DataFrame(fold_results)

print("\nResults for all folds:")
print(results_df.to_string(index=False))

print("\nMean results:")
print(results_df.mean(numeric_only=True))

print("\nStandard deviation:")
print(results_df.std(numeric_only=True))


# -----------------------------
# 6. Save report
# -----------------------------

reports_folder = Path("reports")
reports_folder.mkdir(parents=True, exist_ok=True)

report_path = (
    reports_folder
    / "url_xgboost_cross_validation.csv"
)

results_df.to_csv(
    report_path,
    index=False,
)

print("\nCross-validation report saved in:")
print(report_path)