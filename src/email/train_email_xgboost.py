
from pathlib import Path
import joblib
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
)

from xgboost import XGBClassifier


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data" / "processed" / "email_grouped_splits"
MODEL_DIR = BASE_DIR / "models" / "email_grouped"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

train_df = pd.read_csv(DATA_DIR / "train.csv")
val_df = pd.read_csv(DATA_DIR / "validation.csv")

X_train_text = train_df["Email Text"].fillna("").astype(str)
X_val_text = val_df["Email Text"].fillna("").astype(str)

y_train = train_df["label"]
y_val = val_df["label"]

print("Training TF-IDF...")

vectorizer = TfidfVectorizer(
    max_features=15000,
    ngram_range=(1, 2),
    min_df=2,
    max_df=0.95,
    sublinear_tf=True,
   dtype=np.float32,
)

X_train = vectorizer.fit_transform(X_train_text)
X_val = vectorizer.transform(X_val_text)

print("TF-IDF shape:", X_train.shape)

print("Training XGBoost...")

model = XGBClassifier(
    n_estimators=250,
    max_depth=5,
    learning_rate=0.08,
    subsample=0.8,
    colsample_bytree=0.8,
    objective="binary:logistic",
    eval_metric="logloss",
    tree_method="hist",
    random_state=42,
    n_jobs=4,
)

model.fit(X_train, y_train)

print("Evaluating on validation data...")

predictions = model.predict(X_val)

print("=" * 50)
print("VALIDATION RESULTS")
print("=" * 50)

print("Accuracy:", accuracy_score(y_val, predictions))
print("Precision:", precision_score(y_val, predictions))
print("Recall:", recall_score(y_val, predictions))
print("F1 Score:", f1_score(y_val, predictions))

print("\nClassification Report:")
print(classification_report(y_val, predictions))

print("Confusion Matrix:")
print(confusion_matrix(y_val, predictions))

joblib.dump(
    vectorizer,
    MODEL_DIR / "email_tfidf_vectorizer.joblib"
)

joblib.dump(
    model,
    MODEL_DIR / "email_xgboost_model.joblib"
)

print("=" * 50)
print("Model and vectorizer saved successfully.")
