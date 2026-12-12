from pathlib import Path

import joblib
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


# --------------------------------------------------
# 1. Paths
# --------------------------------------------------

data_path = Path(
    "data/processed/transactions_clean.csv"
)

models_folder = Path("models")
reports_folder = Path("reports")

models_folder.mkdir(
    parents=True,
    exist_ok=True,
)

reports_folder.mkdir(
    parents=True,
    exist_ok=True,
)


# --------------------------------------------------
# 2. Load cleaned dataset
# --------------------------------------------------

if not data_path.exists():
    raise FileNotFoundError(
        f"Dataset not found: {data_path.resolve()}"
    )

print("Loading cleaned transaction dataset...")

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Shape:", df.shape)


# --------------------------------------------------
# 3. Features and target
# --------------------------------------------------

X = df.drop(
    columns=["Class"]
)

y = df["Class"]

print("\nFeatures shape:")
print(X.shape)

print("\nTarget shape:")
print(y.shape)

print("\nClass distribution:")
print(y.value_counts())

print("\nClass percentages:")
print(
    y.value_counts(
        normalize=True
    ).mul(100)
)


# --------------------------------------------------
# 4. Train/Test split
#
# Stratify is very important because fraud cases
# represent only a very small fraction of the data.
# --------------------------------------------------

X_train, X_test, y_train, y_test = (
    train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )
)

print("\nTraining size:")
print(X_train.shape)

print("\nTesting size:")
print(X_test.shape)

print("\nTraining class distribution:")
print(y_train.value_counts())

print("\nTesting class distribution:")
print(y_test.value_counts())


# --------------------------------------------------
# 5. Logistic Regression pipeline
#
# StandardScaler is applied because Time and Amount
# are on different scales from the PCA features.
#
# class_weight='balanced' helps with the severe
# class imbalance.
# --------------------------------------------------

pipeline = Pipeline(
    steps=[
        (
            "scaler",
            StandardScaler(),
        ),
        (
            "model",
            LogisticRegression(
                max_iter=1000,
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ]
)


# --------------------------------------------------
# 6. Train
# --------------------------------------------------

print(
    "\nTraining Transaction "
    "Logistic Regression baseline..."
)

pipeline.fit(
    X_train,
    y_train,
)

print("Training completed.")


# --------------------------------------------------
# 7. Predictions
# --------------------------------------------------

y_pred = pipeline.predict(
    X_test
)

y_probability = (
    pipeline.predict_proba(
        X_test
    )[:, 1]
)


# --------------------------------------------------
# 8. Evaluation
# --------------------------------------------------

accuracy = accuracy_score(
    y_test,
    y_pred,
)

precision = precision_score(
    y_test,
    y_pred,
    zero_division=0,
)

recall = recall_score(
    y_test,
    y_pred,
    zero_division=0,
)

f1 = f1_score(
    y_test,
    y_pred,
    zero_division=0,
)

roc_auc = roc_auc_score(
    y_test,
    y_probability,
)

pr_auc = average_precision_score(
    y_test,
    y_probability,
)

confusion = confusion_matrix(
    y_test,
    y_pred,
)

tn, fp, fn, tp = confusion.ravel()


# --------------------------------------------------
# 9. Print results
# --------------------------------------------------

print("\n==============================")
print("Transaction Baseline Results")
print("==============================")

print("\nAccuracy:")
print(accuracy)

print("\nFraud Precision:")
print(precision)

print("\nFraud Recall:")
print(recall)

print("\nFraud F1 Score:")
print(f1)

print("\nROC-AUC:")
print(roc_auc)

print("\nPR-AUC:")
print(pr_auc)

print("\nConfusion Matrix:")
print(confusion)

print("\nConfusion Matrix Details:")
print("True Negatives:", tn)
print("False Positives:", fp)
print("False Negatives:", fn)
print("True Positives:", tp)

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        y_pred,
        target_names=[
            "Normal",
            "Fraud",
        ],
        digits=6,
        zero_division=0,
    )
)


# --------------------------------------------------
# 10. Save model
# --------------------------------------------------

model_path = (
    models_folder
    / "transaction_logistic_baseline.pkl"
)

joblib.dump(
    pipeline,
    model_path,
)


# --------------------------------------------------
# 11. Save evaluation report
# --------------------------------------------------

report_path = (
    reports_folder
    / "transaction_logistic_baseline_results.csv"
)

results = pd.DataFrame(
    [
        {
            "model": "Logistic Regression",
            "accuracy": accuracy,
            "fraud_precision": precision,
            "fraud_recall": recall,
            "fraud_f1": f1,
            "roc_auc": roc_auc,
            "pr_auc": pr_auc,
            "true_negatives": tn,
            "false_positives": fp,
            "false_negatives": fn,
            "true_positives": tp,
            "training_samples": len(X_train),
            "testing_samples": len(X_test),
        }
    ]
)

results.to_csv(
    report_path,
    index=False,
)


print("\nModel saved in:")
print(model_path)

print("\nEvaluation report saved in:")
print(report_path)