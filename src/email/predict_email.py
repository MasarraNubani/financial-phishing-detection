
from pathlib import Path
import joblib

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_DIR = BASE_DIR / "models" / "email_grouped"
artifact = joblib.load(MODEL_DIR / "email_new_split_xgboost.joblib")
model = artifact["model"]
THRESHOLD = artifact["threshold"]
vectorizer = artifact["vectorizer"]


def predict_email(email_text):
    if not isinstance(email_text, str) or not email_text.strip():
        raise ValueError("Email text cannot be empty.")

    features = vectorizer.transform([email_text])

    phishing_probability = float(
        model.predict_proba(features)[0][1]
    )

    prediction = int(phishing_probability >= THRESHOLD)

    return {
        "event_type": "EMAIL_SECURITY_EVENT",
        "detector": artifact["model_name"],
        "prediction": "PHISHING" if prediction == 1 else "SAFE",
        "phishing_probability": round(phishing_probability, 4),
        "threshold": THRESHOLD
    }


if __name__ == "__main__":
    sample_email = (
        "Dear customer, your bank account has been suspended. "
        "Click the following link immediately to verify your "
        "identity and restore access to your account."
    )

    result = predict_email(sample_email)

    print("=" * 50)
    print("EMAIL DETECTION RESULT")
    print("=" * 50)

    for key, value in result.items():
        print(f"{key}: {value}")
