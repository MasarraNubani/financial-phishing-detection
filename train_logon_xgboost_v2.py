from pathlib import Path
import joblib
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
)

data_dir = Path("data/processed/logon_v2")
model_dir = Path("models/logon_v2")
model_dir.mkdir(parents=True, exist_ok=True)

features = [
    "month",
    "day",
    "hour",
    "minute",
    "day_of_week",
    "minutes_since_previous_event",
    "pc_changed",
    "daily_logon_count",
]

train = pd.read_csv(data_dir / "train.csv")
validation = pd.read_csv(data_dir / "validation.csv")

X_train = train[features]
y_train = train["label"]

X_val = validation[features]
y_val = validation["label"]

negative = (y_train == 0).sum()
positive = (y_train == 1).sum()

model = XGBClassifier(
    n_estimators=700,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.85,
    colsample_bytree=0.9,
    objective="binary:logistic",
    eval_metric="aucpr",
    scale_pos_weight=negative / positive,
    tree_method="hist",
    early_stopping_rounds=35,
    random_state=42,
    n_jobs=-1,
)

print("Training Login XGBoost V2...")

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=False,
)

probabilities = model.predict_proba(X_val)[:, 1]
predictions = (probabilities >= 0.5).astype(int)

print("\nVALIDATION RESULTS")
print("Best iteration:", model.best_iteration)
print("Precision:", precision_score(y_val, predictions, zero_division=0))
print("Recall:", recall_score(y_val, predictions, zero_division=0))
print("F1:", f1_score(y_val, predictions, zero_division=0))
print("PR-AUC:", average_precision_score(y_val, probabilities))

joblib.dump(model, model_dir / "logon_xgboost.joblib")
joblib.dump(features, model_dir / "feature_names.joblib")

print("\nSUCCESS: Login V2 model saved.")
