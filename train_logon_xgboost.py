from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier


# --------------------------------------------------
# 1. File paths
# --------------------------------------------------

data_path = Path("data/processed/logon_features.csv")

models_folder = Path("models")
reports_folder = Path("reports")

models_folder.mkdir(parents=True, exist_ok=True)
reports_folder.mkdir(parents=True, exist_ok=True)

model_path = models_folder / "logon_xgboost_model.pkl"

feature_names_path = (
    models_folder
    / "logon_xgboost_feature_names.pkl"
)

evaluation_path = (
    reports_folder
    / "logon_xgboost_evaluation.csv"
)

feature_importance_path = (
    reports_folder
    / "logon_xgboost_feature_importance.csv"
)


# --------------------------------------------------
# 2. Check that the dataset exists
# --------------------------------------------------

if not data_path.exists():
    raise FileNotFoundError(
        f"Processed login dataset was not found: "
        f"{data_path.resolve()}"
    )


# --------------------------------------------------
# 3. Load dataset
# --------------------------------------------------

print("Loading processed login dataset...")

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Original shape:", df.shape)


# --------------------------------------------------
# 4. Select model features
#
# Direct rule features are excluded because they
# were used to generate the label.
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

X = df[feature_columns].copy()
y = df["label"].copy()

print("\nSelected features:")
print(feature_columns)

print("\nFeatures shape:", X.shape)
print("Target shape:", y.shape)

print("\nLabel distribution:")
print(y.value_counts())

print("\nLabel percentages:")
print(
    y.value_counts(normalize=True).mul(100)
)


# --------------------------------------------------
# 5. Check missing values
# --------------------------------------------------

missing_values = X.isnull().sum()

print("\nMissing values:")
print(missing_values)

if missing_values.sum() > 0:
    raise ValueError(
        "Missing values were found in the model features."
    )


# --------------------------------------------------
# 6. Split dataset
# --------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

print("\nTraining shape:", X_train.shape)
print("Testing shape:", X_test.shape)

print("\nTraining label distribution:")
print(y_train.value_counts())

print("\nTesting label distribution:")
print(y_test.value_counts())


# --------------------------------------------------
# 7. Calculate class weight
#
# The suspicious class is smaller than the normal
# class, so scale_pos_weight helps XGBoost handle
# the imbalance.
# --------------------------------------------------

negative_count = (y_train == 0).sum()
positive_count = (y_train == 1).sum()

scale_pos_weight = (
    negative_count / positive_count
)

print("\nNegative training samples:", negative_count)
print("Positive training samples:", positive_count)
print("Scale pos weight:", scale_pos_weight)


# --------------------------------------------------
# 8. Create XGBoost model
# --------------------------------------------------

model = XGBClassifier(
    n_estimators=250,
    max_depth=6,
    learning_rate=0.08,
    subsample=0.80,
    colsample_bytree=0.80,
    objective="binary:logistic",
    eval_metric="logloss",
    scale_pos_weight=scale_pos_weight,
    random_state=42,
    n_jobs=-1,
)


# --------------------------------------------------
# 9. Train model
# --------------------------------------------------

print("\nTraining XGBoost login model...")

model.fit(
    X_train,
    y_train,
)

print("Training completed.")


# --------------------------------------------------
# 10. Make predictions
# --------------------------------------------------

y_pred = model.predict(X_test)

y_probability = model.predict_proba(
    X_test
)[:, 1]


# --------------------------------------------------
# 11. Evaluate model
# --------------------------------------------------

accuracy = accuracy_score(
    y_test,
    y_pred,
)

precision = precision_score(
    y_test,
    y_pred,
    pos_label=1,
    zero_division=0,
)

recall = recall_score(
    y_test,
    y_pred,
    pos_label=1,
    zero_division=0,
)

f1 = f1_score(
    y_test,
    y_pred,
    pos_label=1,
    zero_division=0,
)

roc_auc = roc_auc_score(
    y_test,
    y_probability,
)

confusion = confusion_matrix(
    y_test,
    y_pred,
)

true_negative = confusion[0, 0]
false_positive = confusion[0, 1]
false_negative = confusion[1, 0]
true_positive = confusion[1, 1]


print("\nAccuracy:", accuracy)

print(
    "Suspicious Login Precision:",
    precision,
)

print(
    "Suspicious Login Recall:",
    recall,
)

print(
    "Suspicious Login F1 Score:",
    f1,
)

print(
    "ROC-AUC:",
    roc_auc,
)

print("\nConfusion Matrix:")
print(confusion)

print("\nConfusion Matrix Details:")
print("True Negatives:", true_negative)
print("False Positives:", false_positive)
print("False Negatives:", false_negative)
print("True Positives:", true_positive)

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        y_pred,
        target_names=[
            "Normal",
            "Suspicious",
        ],
        digits=6,
        zero_division=0,
    )
)


# --------------------------------------------------
# 12. Feature importance
# --------------------------------------------------

feature_importance = pd.DataFrame(
    {
        "feature": feature_columns,
        "importance": model.feature_importances_,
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

print("\nFeature Importance:")
print(feature_importance)


# --------------------------------------------------
# 13. Save evaluation results
# --------------------------------------------------

evaluation_results = pd.DataFrame(
    [
        {
            "model": "XGBoost Login Detection",
            "accuracy": accuracy,
            "suspicious_precision": precision,
            "suspicious_recall": recall,
            "suspicious_f1": f1,
            "roc_auc": roc_auc,
            "true_negatives": true_negative,
            "false_positives": false_positive,
            "false_negatives": false_negative,
            "true_positives": true_positive,
            "training_samples": len(X_train),
            "testing_samples": len(X_test),
            "scale_pos_weight": scale_pos_weight,
        }
    ]
)

evaluation_results.to_csv(
    evaluation_path,
    index=False,
)

feature_importance.to_csv(
    feature_importance_path,
    index=False,
)


# --------------------------------------------------
# 14. Save model and feature names
# --------------------------------------------------

joblib.dump(
    model,
    model_path,
)

joblib.dump(
    feature_columns,
    feature_names_path,
)


print("\nModel saved in:")
print(model_path)

print("\nFeature names saved in:")
print(feature_names_path)

print("\nEvaluation report saved in:")
print(evaluation_path)

print("\nFeature importance saved in:")
print(feature_importance_path)