from pathlib import Path

import joblib
import pandas as pd
from xgboost import XGBClassifier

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
# 2. Load dataset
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


# --------------------------------------------------
# 4. Train/Test split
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
# 5. Calculate scale_pos_weight
#
# This helps XGBoost handle the severe imbalance.
# --------------------------------------------------

negative_samples = int(
    (y_train == 0).sum()
)

positive_samples = int(
    (y_train == 1).sum()
)

scale_pos_weight = (
    negative_samples
    / positive_samples
)

print("\nNegative training samples:")
print(negative_samples)

print("\nPositive training samples:")
print(positive_samples)

print("\nscale_pos_weight:")
print(scale_pos_weight)


# --------------------------------------------------
# 6. Build XGBoost model
# --------------------------------------------------

model = XGBClassifier(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.80,
    colsample_bytree=0.80,
    objective="binary:logistic",
    eval_metric="logloss",
    scale_pos_weight=scale_pos_weight,
    random_state=42,
    n_jobs=-1,
)


# --------------------------------------------------
# 7. Train model
# --------------------------------------------------

print(
    "\nTraining Transaction "
    "XGBoost model..."
)

model.fit(
    X_train,
    y_train,
)

print("Training completed.")


# --------------------------------------------------
# 8. Predictions
# --------------------------------------------------

y_pred = model.predict(
    X_test
)

y_probability = (
    model.predict_proba(
        X_test
    )[:, 1]
)


# --------------------------------------------------
# 9. Evaluation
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
# 10. Print results
# --------------------------------------------------

print("\n==============================")
print("Transaction XGBoost Results")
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
# 11. Feature Importance
# --------------------------------------------------

feature_importance = pd.DataFrame(
    {
        "feature": X.columns,
        "importance": (
            model.feature_importances_
        ),
    }
)

feature_importance = (
    feature_importance
    .sort_values(
        by="importance",
        ascending=False,
    )
    .reset_index(drop=True)
)

print("\nTop 15 Important Features:")
print(
    feature_importance.head(15)
)


# --------------------------------------------------
# 12. Save model
# --------------------------------------------------

model_path = (
    models_folder
    / "transaction_xgboost_model.pkl"
)

joblib.dump(
    model,
    model_path,
)


# --------------------------------------------------
# 13. Save feature names
# --------------------------------------------------

feature_names_path = (
    models_folder
    / "transaction_xgboost_feature_names.pkl"
)

joblib.dump(
    X.columns.tolist(),
    feature_names_path,
)


# --------------------------------------------------
# 14. Save evaluation results
# --------------------------------------------------

evaluation_path = (
    reports_folder
    / "transaction_xgboost_evaluation.csv"
)

evaluation_results = pd.DataFrame(
    [
        {
            "model": "XGBoost",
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
            "scale_pos_weight": (
                scale_pos_weight
            ),
            "training_samples": (
                len(X_train)
            ),
            "testing_samples": (
                len(X_test)
            ),
        }
    ]
)

evaluation_results.to_csv(
    evaluation_path,
    index=False,
)


# --------------------------------------------------
# 15. Save feature importance
# --------------------------------------------------

importance_path = (
    reports_folder
    / "transaction_xgboost_feature_importance.csv"
)

feature_importance.to_csv(
    importance_path,
    index=False,
)


# --------------------------------------------------
# 16. Final output
# --------------------------------------------------

print("\nModel saved in:")
print(model_path)

print("\nFeature names saved in:")
print(feature_names_path)

print("\nEvaluation report saved in:")
print(evaluation_path)

print("\nFeature importance saved in:")
print(importance_path)