
from src.url.predict_url import predict_url
from src.correlation.event_schema import create_security_event


def create_url_event(user_id, url, timestamp=None):
    """Create a unified event from a real URL model prediction."""

    result = predict_url(url)

    ml_prediction = (
        1 if result["prediction"] == "PHISHING" else 0
    )

    return create_security_event(
        user_id=user_id,
        event_type="url",
        source="XGBoost_URL_PhiUSIIL_NewSplit",
        ml_prediction=ml_prediction,
        ml_probability=result["phishing_probability"],
        timestamp=timestamp,
        details={
            "url": url,
            "classification": result["prediction"],
            "decision_threshold": result["threshold"],
            "model": result["model"],
            "feature_count": result["feature_count"],
        }
    )
