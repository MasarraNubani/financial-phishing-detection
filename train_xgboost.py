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
)
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier


# -----------------------------
# 1. Read dataset
# -----------------------------

data_path = Path("data/raw/urls/PhiUSIIL_Phishing_URL_Dataset.csv")

if not data_path.exists():
    raise FileNotFoundError(f"Dataset not found: {data_path.resolve()}")

df = pd.read_csv(data_path)

print("Dataset loaded successfully.")
print("Original shape:", df.shape)


# -----------------------------
# 2. Remove text columns
#    and URLSimilarityIndex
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

print("Shape after dropping selected columns:", df.shape)


# -----------------------------
# 3. Separate features and label
# -----------------------------

X = df.drop(columns=["label"])
y = df["label"]

print("Features shape:", X.shape)
print("Target shape:", y.shape)


# -----------------------------
# 4. Split dataset
# -----------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

print("Training features shape:", X_train.shape)
print("Testing features shape:", X_test.shape)


# -----------------------------
# 5. Create XGBoost model
# -----------------------------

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


# -----------------------------
# 6. Train model
# -----------------------------

print("\nTraining XGBoost model without URLSimilarityIndex...")

model.fit(X_train, y_train)

print("Training completed.")


# -----------------------------
# 7. Make predictions
# -----------------------------

y_pred = model.predict(X_test)


# -----------------------------
# 8. Evaluate model
# -----------------------------

accuracy = accuracy_score(y_test, y_pred)

print("\nAccuracy:", accuracy)

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        y_pred,
        target_names=["Phishing", "Legitimate"],
        digits=6,
    )
)

phishing_precision = precision_score(
    y_test,
    y_pred,
    pos_label=0,
)

phishing_recall = recall_score(
    y_test,
    y_pred,
    pos_label=0,
)

phishing_f1 = f1_score(
    y_test,
    y_pred,
    pos_label=0,
)

print("Phishing Precision:", phishing_precision)
print("Phishing Recall:", phishing_recall)
print("Phishing F1 Score:", phishing_f1)


# -----------------------------
# 9. Feature importance
# -----------------------------

feature_importance = pd.DataFrame(
    {
        "feature": X.columns,
        "importance": model.feature_importances_,
    }
).sort_values(
    by="importance",
    ascending=False,
)

print("\nTop 15 Important Features:")
print(feature_importance.head(15).to_string(index=False))


# -----------------------------
# 10. Save evaluation results
# -----------------------------

evaluation_results = pd.DataFrame(
    [
        {
            "experiment": "XGBoost without URLSimilarityIndex",
            "accuracy": accuracy,
            "phishing_precision": phishing_precision,
            "phishing_recall": phishing_recall,
            "phishing_f1_score": phishing_f1,
            "number_of_features": X.shape[1],
        }
    ]
)


# -----------------------------
# 11. Create output folders
# -----------------------------

models_folder = Path("models")
reports_folder = Path("reports")

models_folder.mkdir(parents=True, exist_ok=True)
reports_folder.mkdir(parents=True, exist_ok=True)


# -----------------------------
# 12. Save model and reports
# -----------------------------

model_path = models_folder / "url_xgboost_without_similarity_externalref.pkl"

feature_names_path = (
    models_folder
    / "url_feature_names_without_similarity_externalref.pkl"
)

importance_path = (
    reports_folder
    / "url_feature_importance_without_similarity_externalref.csv"
)

evaluation_path = (
    reports_folder
    / "url_evaluation_without_similarity_externalref.csv"
)

joblib.dump(
    model,
    model_path,
)

joblib.dump(
    list(X.columns),
    feature_names_path,
)

feature_importance.to_csv(
    importance_path,
    index=False,
)

evaluation_results.to_csv(
    evaluation_path,
    index=False,
)


# -----------------------------
# 13. Print saved file locations
# -----------------------------

print("\nModel saved in:")
print(model_path)

print("\nFeature names saved in:")
print(feature_names_path)

print("\nFeature importance saved in:")
print(importance_path)

print("\nEvaluation results saved in:")
print(evaluation_path)