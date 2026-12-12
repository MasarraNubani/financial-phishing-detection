from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from src.transaction.predict_transaction import predict_transaction
from src.correlation.event_schema import create_security_event


def create_transaction_event(
    user_id: str,
    transaction: dict,
    timestamp: str = None,
):
    """
    Analyze a transaction using XGBoost V2
    and convert its result into a Unified Security Event.
    """

    # Step 1: Run transaction fraud detector
    result = predict_transaction(transaction)

    # Step 2: Convert classification into numeric label
    ml_prediction = (
        1 if result["prediction"] == "SUSPICIOUS" else 0
    )

    # Step 3: Extract fraud probability
    ml_probability = result["fraud_probability"]

    # Step 4: Create unified security event
    event = create_security_event(
        user_id=user_id,
        event_type="transaction",
        source="XGBoost_Transaction_V2",
        ml_prediction=ml_prediction,
        ml_probability=ml_probability,
        timestamp=timestamp,
        details={
            "amount": transaction.get("Amount"),
            "transaction_time": transaction.get("Time"),
            "classification": result["prediction"],
            "decision_threshold": result["threshold"],
            "model": result["model"],
        },
    )

    return event
