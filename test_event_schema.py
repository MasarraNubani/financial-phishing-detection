from src.correlation.event_schema import (
    create_security_event,
)


# ==================================================
# Test 1: URL Phishing Event
# ==================================================

url_event = create_security_event(
    user_id="user_001",
    event_type="url",
    source="url_xgboost_model",
    ml_prediction=1,
    ml_probability=0.96,
    details={
        "url": "http://example-phishing-site.com",
    },
)


# ==================================================
# Test 2: Suspicious Login Event
# ==================================================

login_event = create_security_event(
    user_id="user_001",
    event_type="login",
    source="logon_xgboost_model",
    ml_prediction=1,
    ml_probability=0.84,
    details={
        "pc": "PC-999",
        "pc_changed": 1,
    },
)


# ==================================================
# Test 3: Fraudulent Transaction Event
# ==================================================

transaction_event = create_security_event(
    user_id="user_001",
    event_type="transaction",
    source="transaction_xgboost_model",
    ml_prediction=1,
    ml_probability=0.93,
    details={
        "amount": 529.00,
    },
)


# ==================================================
# Print Results
# ==================================================

print("\nURL EVENT")
print(url_event.to_dict())

print("\nLOGIN EVENT")
print(login_event.to_dict())

print("\nTRANSACTION EVENT")
print(transaction_event.to_dict())