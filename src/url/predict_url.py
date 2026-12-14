
from pathlib import Path
from functools import lru_cache
import sys

import joblib
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from url_feature_extractor import (
    FEATURE_NAMES,
    extract_url_features,
)

MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "url_only"
    / "url_only_xgboost.joblib"
)

THRESHOLD = 0.7365750074386597
DEPLOYED_MODEL_PATH = PROJECT_ROOT / "models" / "url_only" / "url_balanced_phiusiil_xgboost.joblib"

_model = None


def get_model():
    """Load the original PhiUSIIL model for historical evaluation."""
    global _model

    if _model is None:
        _model = joblib.load(MODEL_PATH)

        if list(_model.feature_names_in_) != FEATURE_NAMES:
            raise RuntimeError(
                "Model features do not match the URL extractor"
            )

    return _model


@lru_cache(maxsize=1)
def get_deployed_model():
    artifact = joblib.load(DEPLOYED_MODEL_PATH)
    if artifact["feature_names"] != FEATURE_NAMES or list(artifact["model"].feature_names_in_) != FEATURE_NAMES:
        raise RuntimeError("Deployed URL model features do not match the URL extractor")
    if not 0 <= artifact["threshold"] <= 1:
        raise RuntimeError("Deployed URL model has an invalid threshold")
    return artifact


def predict_url(url: str) -> dict:
    features = extract_url_features(url)

    X = pd.DataFrame([features], columns=FEATURE_NAMES)

    artifact = get_deployed_model()
    model = artifact["model"]
    threshold = artifact["threshold"]

    phishing_probability = float(
        model.predict_proba(X)[0, 1]
    )

    prediction = (
        "PHISHING"
        if phishing_probability >= threshold
        else "LEGITIMATE"
    )

    return {
        "url": url,
        "prediction": prediction,
        "phishing_probability": round(
            phishing_probability, 6
        ),
        "threshold": threshold,
        "model": artifact["model_name"],
        "feature_count": len(FEATURE_NAMES),
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = input("Enter URL: ").strip()

    try:
        result = predict_url(url)

        print("\nURL PREDICTION RESULT")
        print("-" * 40)

        for key, value in result.items():
            print(f"{key}: {value}")

    except (ValueError, RuntimeError) as error:
        print(f"ERROR: {error}")
        sys.exit(1)
