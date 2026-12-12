from collections import Counter
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "logon_v2"
THRESHOLD = 0.9091595411300659

_model = None
_features = None


def load_model():
    global _model, _features

    if _model is None:
        _model = joblib.load(MODEL_DIR / "logon_xgboost.joblib")
        _features = joblib.load(MODEL_DIR / "feature_names.joblib")

    return _model, _features


def predict_login(user, pc, event_time, history):
    """
    Predict suspicious login behavior.

    history: list of previous events, each containing:
        user, pc, activity, datetime

    Events must be from a trusted source.
    """

    current_time = pd.Timestamp(event_time)

    if pd.isna(current_time):
        raise ValueError("Invalid event_time")

    if current_time.tzinfo is None:
        raise ValueError(
            "event_time must include a timezone offset"
        )

    if not user or not pc:
        raise ValueError("user and pc are required")

    previous_events = []

    for event in history:
        if event["user"] != user:
            continue

        previous_time = pd.Timestamp(event["datetime"])

        if previous_time.tzinfo is None:
            raise ValueError(
                "History timestamps must include timezone offsets"
            )

        if previous_time >= current_time:
            continue

        previous_events.append(
            {
                "pc": event["pc"],
                "activity": event["activity"],
                "datetime": previous_time,
            }
        )

    previous_events.sort(key=lambda e: e["datetime"])

    if previous_events:
        last_event = previous_events[-1]

        minutes_since_previous_event = (
            current_time - last_event["datetime"]
        ).total_seconds() / 60

        pc_changed = int(last_event["pc"] != pc)
    else:
        minutes_since_previous_event = -1
        pc_changed = 0

    # Count logons already observed today.
    # This includes the current login attempt.
    daily_logon_count = 1

    for event in previous_events:
        if (
            event["activity"] == "Logon"
            and event["datetime"].date() == current_time.date()
        ):
            daily_logon_count += 1

    # Extract local clock features from the event timestamp.
    features = {
        "month": current_time.month,
        "day": current_time.day,
        "hour": current_time.hour,
        "minute": current_time.minute,
        "day_of_week": current_time.dayofweek,
        "minutes_since_previous_event": minutes_since_previous_event,
        "pc_changed": pc_changed,
        "daily_logon_count": daily_logon_count,
    }

    model, feature_names = load_model()

    X = pd.DataFrame([features])[feature_names]

    probability = float(model.predict_proba(X)[0, 1])

    return {
        "user": user,
        "pc": pc,
        "event_time": current_time.isoformat(),
        "prediction": (
            "SUSPICIOUS"
            if probability >= THRESHOLD
            else "NORMAL"
        ),
        "suspicious_probability": probability,
        "threshold": THRESHOLD,
        "model": "login_xgboost_v2",
        "features": features,
    }
