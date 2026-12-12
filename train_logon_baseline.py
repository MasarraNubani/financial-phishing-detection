from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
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
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


# --------------------------------------------------
# 1. Load processed login dataset
# --------------------------------------------------

data_path = Path("data/processed/logon_features.csv")

if not data_path.exists():
    raise FileNotFoundError(
        f"Processed login dataset not found: {data_path.resolve()}"
    )

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Original shape:", df.shape)


# --------------------------------------------------
# 2. Select model features
#
# We exclude the direct rule-based features used
# to generate the label in order to reduce
# target leakage.
# --------------------------------------------------

numeric_features = [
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

categorical_features = [
    "pc",
]

selected_features = numeric_features + categorical_features

X = df[selected_features]
y = df["label"]

print("\nSelected numeric features:")
print(numeric_features)

print("\nSelected categorical features:")
print(categorical_features)

print("\nFeatures shape:", X.shape)
print("Target shape:", y.shape)

print("\nLabel distribution:")
print(y.value_counts())

print("\nLabel percentages:")
print(y.value_counts(normalize=True).mul(100))


# --------------------------------------------------
# 3. Check for missing values
# --------------------------------------------------

missing_values = X.isnull().sum()

print("\nMissing values in selected features:")
print(missing_values)

if missing_values.sum() > 0:
    raise ValueError(
        "Missing values were found in the selected model features."
    )


# --------------------------------------------------
# 4. Split dataset
# --------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

print("\nTraining size:", X_train.shape)
print("Testing size:", X_test.shape)

print("\nTraining label distribution:")
print(y_train.value_counts())

print("\nTesting label distribution:")
print(y_test.value_counts())


# --------------------------------------------------
# 5. Preprocessing
#
# Numerical features:
# StandardScaler
#
# Categorical features:
# OneHotEncoder
# --------------------------------------------------

preprocessor = ColumnTransformer(
    transformers=[
        (
            "numeric",
            StandardScaler(),
            numeric_features,
        ),
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore",
            ),
            categorical_features,
        ),
    ],
    remainder="drop",
)


# --------------------------------------------------
# 6. Create baseline model
#
# class_weight="balanced" helps the model deal
# with the imbalance between normal and
# suspicious login events.
# --------------------------------------------------

model = LogisticRegression(
    max_iter=1000,
    class_weight="balanced",
    random_state=42,
    solver="liblinear",
)


pipeline = Pipeline(
    steps=[
        ("preprocessor", preprocessor),
        ("model", model),
    ]
)


# --------------------------------------------------
# 7. Train model
# --------------------------------------------------

print("\nTraining Logistic Regression baseline...")

pipeline.fit(X_train, y_train)

print("Training completed.")


# --------------------------------------------------
# 8. Make predictions
# --------------------------------------------------

y_pred = pipeline.predict(X_test)

y_probability = pipeline.predict_proba(X_test)[:, 1]


# --------------------------------------------------
# 9. Evaluate model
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
# 10. Save model and evaluation results
# --------------------------------------------------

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

model_path = (
    models_folder
    / "logon_logistic_baseline_no_direct_leakage.pkl"
)

report_path = (
    reports_folder
    / "logon_logistic_baseline_no_direct_leakage_results.csv"
)


evaluation_results = pd.DataFrame(
    [
        {
            "model": (
                "Logistic Regression "
                "without direct rule features"
            ),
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
            "number_of_features_before_encoding": len(
                selected_features
            ),
        }
    ]
)


joblib.dump(
    pipeline,
    model_path,
)

evaluation_results.to_csv(
    report_path,
    index=False,
)


print("\nModel saved in:")
print(model_path)

print("\nEvaluation report saved in:")
print(report_path)