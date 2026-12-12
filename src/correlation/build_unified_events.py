from pathlib import Path
import json
import random
from datetime import datetime, timedelta, timezone

from event_schema import create_security_event


# ==================================================
# Configuration
# ==================================================

random.seed(42)

OUTPUT_FOLDER = Path("data/unified")
OUTPUT_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

JSON_OUTPUT = (
    OUTPUT_FOLDER
    / "unified_security_events.json"
)

CSV_OUTPUT = (
    OUTPUT_FOLDER
    / "unified_security_events.csv"
)


# ==================================================
# Helper Function
# ==================================================

def make_timestamp(
    base_time,
    minutes_after
):
    """
    Create ISO timestamp relative to base time.
    """

    return (
        base_time
        + timedelta(minutes=minutes_after)
    ).isoformat()


# ==================================================
# Base Time
# ==================================================

base_time = datetime(
    2026,
    9,
    19,
    10,
    0,
    0,
    tzinfo=timezone.utc
)


# ==================================================
# Create Unified Events
# ==================================================

events = []


# ==================================================
# Scenario 1
#
# High-risk sequence:
# Phishing URL -> Suspicious Login -> Fraud Transaction
# Same synthetic user within a short time window.
# ==================================================

user = "user_001"

events.append(
    create_security_event(
        user_id=user,
        event_type="url",
        source="url_xgboost_model",
        ml_prediction=1,
        ml_probability=0.96,
        timestamp=make_timestamp(
            base_time,
            0
        ),
        details={
            "url": (
                "http://example-phishing-site.com"
            ),
            "scenario": "high_risk_sequence",
        },
    )
)

events.append(
    create_security_event(
        user_id=user,
        event_type="login",
        source="logon_xgboost_model",
        ml_prediction=1,
        ml_probability=0.84,
        timestamp=make_timestamp(
            base_time,
            12
        ),
        details={
            "pc": "PC-999",
            "pc_changed": 1,
            "scenario": "high_risk_sequence",
        },
    )
)

events.append(
    create_security_event(
        user_id=user,
        event_type="transaction",
        source="transaction_xgboost_model",
        ml_prediction=1,
        ml_probability=0.93,
        timestamp=make_timestamp(
            base_time,
            25
        ),
        details={
            "amount": 529.00,
            "scenario": "high_risk_sequence",
        },
    )
)


# ==================================================
# Scenario 2
#
# Suspicious URL only.
# ==================================================

events.append(
    create_security_event(
        user_id="user_002",
        event_type="url",
        source="url_xgboost_model",
        ml_prediction=1,
        ml_probability=0.78,
        timestamp=make_timestamp(
            base_time,
            40
        ),
        details={
            "url": (
                "http://suspicious-example.com"
            ),
            "scenario": "url_only",
        },
    )
)


# ==================================================
# Scenario 3
#
# Suspicious Login only.
# ==================================================

events.append(
    create_security_event(
        user_id="user_003",
        event_type="login",
        source="logon_xgboost_model",
        ml_prediction=1,
        ml_probability=0.81,
        timestamp=make_timestamp(
            base_time,
            55
        ),
        details={
            "pc": "PC-777",
            "pc_changed": 1,
            "scenario": "login_only",
        },
    )
)


# ==================================================
# Scenario 4
#
# Suspicious Transaction only.
# ==================================================

events.append(
    create_security_event(
        user_id="user_004",
        event_type="transaction",
        source="transaction_xgboost_model",
        ml_prediction=1,
        ml_probability=0.88,
        timestamp=make_timestamp(
            base_time,
            70
        ),
        details={
            "amount": 239.93,
            "scenario": "transaction_only",
        },
    )
)


# ==================================================
# Scenario 5
#
# Normal sequence.
# ==================================================

normal_user = "user_005"

events.append(
    create_security_event(
        user_id=normal_user,
        event_type="url",
        source="url_xgboost_model",
        ml_prediction=0,
        ml_probability=0.08,
        timestamp=make_timestamp(
            base_time,
            90
        ),
        details={
            "url": "https://example.com",
            "scenario": "normal_sequence",
        },
    )
)

events.append(
    create_security_event(
        user_id=normal_user,
        event_type="login",
        source="logon_xgboost_model",
        ml_prediction=0,
        ml_probability=0.12,
        timestamp=make_timestamp(
            base_time,
            100
        ),
        details={
            "pc": "PC-101",
            "pc_changed": 0,
            "scenario": "normal_sequence",
        },
    )
)

events.append(
    create_security_event(
        user_id=normal_user,
        event_type="transaction",
        source="transaction_xgboost_model",
        ml_prediction=0,
        ml_probability=0.05,
        timestamp=make_timestamp(
            base_time,
            115
        ),
        details={
            "amount": 22.00,
            "scenario": "normal_sequence",
        },
    )
)


# ==================================================
# Convert Events to Dictionaries
# ==================================================

event_dicts = [
    event.to_dict()
    for event in events
]


# ==================================================
# Sort by Timestamp
# ==================================================

event_dicts = sorted(
    event_dicts,
    key=lambda event: event["timestamp"]
)


# ==================================================
# Save JSON
# ==================================================

with open(
    JSON_OUTPUT,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        event_dicts,
        file,
        indent=4,
        ensure_ascii=False
    )


# ==================================================
# Save CSV
# ==================================================

import pandas as pd

csv_records = []

for event in event_dicts:

    csv_records.append(
        {
            "event_id": event["event_id"],
            "timestamp": event["timestamp"],
            "user_id": event["user_id"],
            "event_type": event["event_type"],
            "source": event["source"],
            "ml_prediction": (
                event["ml_prediction"]
            ),
            "ml_probability": (
                event["ml_probability"]
            ),
            "severity": event["severity"],
            "details": json.dumps(
                event["details"],
                ensure_ascii=False
            ),
        }
    )

df = pd.DataFrame(
    csv_records
)

df.to_csv(
    CSV_OUTPUT,
    index=False
)


# ==================================================
# Print Summary
# ==================================================

print("\n================================")
print("Unified Event Dataset Created")
print("================================")

print(
    "\nTotal Events:",
    len(event_dicts)
)

print(
    "\nEvent Type Distribution:"
)

print(
    df["event_type"]
    .value_counts()
)

print(
    "\nSeverity Distribution:"
)

print(
    df["severity"]
    .value_counts()
)

print(
    "\nPrediction Distribution:"
)

print(
    df["ml_prediction"]
    .value_counts()
)

print(
    "\nEvents:"
)

print(
    df[
        [
            "timestamp",
            "user_id",
            "event_type",
            "ml_prediction",
            "ml_probability",
            "severity",
        ]
    ].to_string(
        index=False
    )
)

print(
    "\nJSON saved in:"
)

print(JSON_OUTPUT)

print(
    "\nCSV saved in:"
)

print(CSV_OUTPUT)