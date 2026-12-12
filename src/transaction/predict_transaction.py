from pathlib import Path
import math

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "transaction_comparison"
FEATURE_DIR = ROOT / "models" / "transaction_v2"

_model = None
_features = None


def load_model():
    global _model, _features

    if _model is None:
        _model = joblib.load(
            MODEL_DIR / "transaction_unweighted.joblib"
        )

        _features = joblib.load(
            FEATURE_DIR / "feature_names.joblib"
        )

    return _model, _features


def predict_transaction(transaction):
    if not isinstance(transaction, dict):
        raise TypeError("Transaction must be a dictionary")

    model, feature_names = load_model()

    missing = [
        name for name in feature_names
        if name not in transaction
    ]

    if missing:
        raise ValueError(
            f"Missing transaction features: {missing}"
        )

    values = {}

    for name in feature_names:
        try:
            value = float(transaction[name])
        except (TypeError, ValueError):
            raise ValueError(
                f"Invalid numeric value for {name}"
            )

        if not math.isfinite(value):
            raise ValueError(
                f"Non-finite value for {name}"
            )

        values[name] = value

    if values["Amount"] < 0:
        raise ValueError("Amount cannot be negative")

    if values["Time"] < 0:
        raise ValueError("Time cannot be negative")

    X = pd.DataFrame([values], columns=feature_names)

    probability = float(model.predict_proba(X)[0, 1])

    threshold = float(joblib.load(MODEL_DIR / "threshold.joblib"))

    return {
        "prediction": (
            "SUSPICIOUS"
            if probability >= threshold
            else "NORMAL"
        ),
        "fraud_probability": probability,
        "threshold": threshold,
        "model": "transaction_xgboost_unweighted",
        "feature_count": len(feature_names),
    }
