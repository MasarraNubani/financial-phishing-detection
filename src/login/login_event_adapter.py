
from src.login.predict_login import predict_login
from src.correlation.event_schema import create_security_event


def create_login_event(
    user_id,
    pc,
    event_time,
    history,
):
    """Convert a real login model prediction into a security event."""

    result = predict_login(
        user=user_id,
        pc=pc,
        event_time=event_time,
        history=history,
    )

    ml_prediction = (
        1 if result["prediction"] == "SUSPICIOUS" else 0
    )

    return create_security_event(
        user_id=user_id,
        event_type="login",
        source="XGBoost_Login_V2",
        ml_prediction=ml_prediction,
        ml_probability=result["suspicious_probability"],
        timestamp=result["event_time"],
        details={
            "pc": pc,
            "activity": "Logon",
            "classification": result["prediction"],
            "decision_threshold": result["threshold"],
            "model": result["model"],
            "features": result["features"],
            "history_event_count": len(history),
        },
    )
