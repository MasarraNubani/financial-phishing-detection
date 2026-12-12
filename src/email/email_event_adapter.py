
from pathlib import Path
import sys

# Add project root to Python path
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from src.email.predict_email import predict_email
from src.correlation.event_schema import create_security_event


def create_email_event(
    user_id: str,
    email_text: str,
    sender: str = "unknown",
    subject: str = "",
    timestamp: str = None,
):
    """
    Analyze an email using the deployed classifier and convert
    the prediction into a Unified Security Event.
    """

    # Step 1: Run Email Phishing Detector
    result = predict_email(email_text)

    # Step 2: Convert prediction into numeric label
    ml_prediction = (
        1 if result["prediction"] == "PHISHING" else 0
    )

    # Step 3: Get phishing score
    ml_probability = result["phishing_probability"]

    # Step 4: Create unified event
    event = create_security_event(
        user_id=user_id,
        event_type="email",
        source=result["detector"],
        ml_prediction=ml_prediction,
        ml_probability=ml_probability,
        timestamp=timestamp,
        details={
            "sender": sender,
            "subject": subject,
            "email_text": email_text,
            "classification": result["prediction"],
            "model": result["detector"],
            "decision_threshold": result["threshold"],
        },
    )

    return event


if __name__ == "__main__":

    sample_email = (
        "Dear customer, your bank account has been suspended. "
        "Click the following link immediately to verify your "
        "identity and restore access to your account."
    )

    event = create_email_event(
        user_id="user_001",
        email_text=sample_email,
        sender="security@fake-bank.example",
        subject="Urgent Account Verification",
    )

    print("=" * 50)
    print("UNIFIED EMAIL SECURITY EVENT")
    print("=" * 50)

    import json
    print(json.dumps(event.to_dict(), indent=4))
