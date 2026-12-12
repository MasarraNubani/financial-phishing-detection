from pathlib import Path

import joblib
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import average_precision_score

DATA_DIR = Path("data/processed/transaction_temporal")
MODEL_DIR = Path("models/transaction_v2")
MODEL_DIR.mkdir(parents=True, exist_ok=True)

train = pd.read_csv(DATA_DIR / "train.csv")
validation = pd.read_csv(DATA_DIR / "validation.csv")

features = [c for c in train.columns if c != "Class"]

X_train = train[features]
y_train = train["Class"]

X_val = validation[features]
y_val = validation["Class"]

negative = int((y_train == 0).sum())
positive = int((y_train == 1).sum())

scale_pos_weight = negative / positive

print("TRAIN ROWS:", len(train))
print("VALIDATION ROWS:", len(validation))
print("FEATURE COUNT:", len(features))
print("SCALE POS WEIGHT:", scale_pos_weight)

model = XGBClassifier(
    n_estimators=1000,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.85,
    colsample_bytree=0.85,
    objective="binary:logistic",
    eval_metric="aucpr",
    scale_pos_weight=scale_pos_weight,
    random_state=42,
    n_jobs=-1,
    tree_method="hist",
    early_stopping_rounds=50,
)

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=False,
)

val_prob = model.predict_proba(X_val)[:, 1]
val_pr_auc = average_precision_score(y_val, val_prob)

joblib.dump(
    model,
    MODEL_DIR / "transaction_xgboost.joblib",
)

joblib.dump(
    features,
    MODEL_DIR / "feature_names.joblib",
)

print("\nBEST ITERATION:", model.best_iteration)
print("VALIDATION PR-AUC:", val_pr_auc)
print("MODEL SAVED:", MODEL_DIR / "transaction_xgboost.joblib")
print("FEATURES SAVED:", MODEL_DIR / "feature_names.joblib")

print("\nSUCCESS: Transaction XGBoost V2 trained.")
