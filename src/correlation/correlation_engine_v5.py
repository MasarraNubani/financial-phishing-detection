from pathlib import Path
from datetime import datetime
import json
import uuid

import pandas as pd


# ==================================================
# Configuration
# ==================================================

INPUT_FILE = Path("data/unified/unified_security_events_v2_test.json")
OUTPUT_FOLDER = Path("data/unified")
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_FOLDER / "correlated_incidents_v5_test.json"
CSV_OUTPUT_FILE = OUTPUT_FOLDER / "correlated_incidents_v5_test.csv"

# Correlation time window in minutes
CORRELATION_WINDOW_MINUTES = 60


# ==================================================
# Load Unified Events
# ==================================================

def correlate_event_window(user_id, user_events):
    """Correlate suspicious events for one user within the time window."""

    suspicious_events = [
        event for event in user_events if event["ml_prediction"] == 1
    ]

    if len(suspicious_events) < 2:
        return None

    if all(
        event["event_type"] == "url"
        and event.get("details", {}).get("collection_source") == "gmail"
        for event in suspicious_events
    ):
        return None

    suspicious_events = sorted(
        suspicious_events, key=lambda event: event["_datetime"]
    )

    first_event = suspicious_events[0]
    last_event = suspicious_events[-1]
    time_difference = last_event["_datetime"] - first_event["_datetime"]
    time_difference_minutes = time_difference.total_seconds() / 60

    if time_difference_minutes > CORRELATION_WINDOW_MINUTES:
        return None

    unique_event_types = sorted({
        event["event_type"] for event in suspicious_events
    })

    probabilities = [
        event["ml_probability"] for event in suspicious_events
    ]
    average_probability = sum(probabilities) / len(probabilities)
    max_probability = max(probabilities)

    # ------------------------------------------------
    # Determine Attack Pattern
    # More specific patterns must be checked first.
    # These are heuristic correlation labels, not
    # proof that the described attack occurred.
    # ------------------------------------------------

    event_type_set = set(unique_event_types)

    if {"email", "url", "login", "transaction"}.issubset(event_type_set):
        attack_pattern = "EMAIL_PHISHING_ACCOUNT_TAKEOVER_FRAUD"
        correlation_level = "CRITICAL"

    elif {"email", "url", "login"}.issubset(event_type_set):
        attack_pattern = "EMAIL_PHISHING_LOGIN_COMPROMISE"
        correlation_level = "HIGH"

    elif {"email", "url"}.issubset(event_type_set):
        attack_pattern = "EMAIL_PHISHING_URL_ACTIVITY"
        correlation_level = "HIGH"

    elif {"url", "login", "transaction"}.issubset(event_type_set):
        attack_pattern = "PHISHING_ACCOUNT_TAKEOVER_FRAUD"
        correlation_level = "CRITICAL"

    elif {"url", "login"}.issubset(event_type_set):
        attack_pattern = "PHISHING_LOGIN_COMPROMISE"
        correlation_level = "HIGH"

    elif {"login", "transaction"}.issubset(event_type_set):
        attack_pattern = "ACCOUNT_TAKEOVER_FRAUD"
        correlation_level = "HIGH"

    elif {"url", "transaction"}.issubset(event_type_set):
        attack_pattern = "PHISHING_TRANSACTION_ACTIVITY"
        correlation_level = "HIGH"

    else:
        attack_pattern = "MULTIPLE_SUSPICIOUS_EVENTS"
        correlation_level = "MEDIUM"

    # ------------------------------------------------
    # Prepare Event References
    # ------------------------------------------------

    event_references = []
    for event in suspicious_events:
        event_references.append({
            "event_id": event["event_id"],
            "timestamp": event["timestamp"],
            "event_type": event["event_type"],
            "source": event["source"],
            "ml_probability": event["ml_probability"],
            "severity": event["severity"],
            "details": event["details"],
        })

    # ------------------------------------------------
    # Create Incident
    # ------------------------------------------------

    incident = {
        "incident_id": str(uuid.uuid5(
            uuid.NAMESPACE_URL,
            "financial-phishing-incident-v1:"
            + str(user_id)
            + ":"
            + "|".join(sorted(
                str(event["event_id"])
                for event in suspicious_events
            ))
        )),
        "user_id": user_id,
        "start_time": first_event["timestamp"],
        "end_time": last_event["timestamp"],
        "duration_minutes": round(time_difference_minutes, 2),
        "event_count": len(suspicious_events),
        "event_types": unique_event_types,
        "attack_pattern": attack_pattern,
        "correlation_level": correlation_level,
        "average_ml_probability": round(average_probability, 4),
        "max_ml_probability": round(max_probability, 4),
        "events": event_references,
    }
    return incident




def correlate_user_events(user_id, user_events):
    """Find maximal overlapping 60-minute suspicious-event windows."""

    suspicious = sorted(
        [
            event for event in user_events
            if event["ml_prediction"] == 1
        ],
        key=lambda event: event["_datetime"]
    )

    if len(suspicious) < 2:
        return []

    windows = []
    right = 0

    for left in range(len(suspicious)):
        if right < left:
            right = left

        while right < len(suspicious):
            elapsed = (
                suspicious[right]["_datetime"]
                - suspicious[left]["_datetime"]
            ).total_seconds() / 60

            if elapsed > CORRELATION_WINDOW_MINUTES:
                break

            right += 1

        window = suspicious[left:right]

        if len(window) >= 2:
            windows.append(window)

    # Remove windows fully contained in larger windows.
    maximal_windows = []

    for window in windows:
        window_ids = {
            event["event_id"] for event in window
        }

        contained = any(
            window_ids < {
                event["event_id"] for event in other
            }
            for other in windows
        )

        if not contained:
            maximal_windows.append(window)

    incidents = []
    seen = set()

    for window in maximal_windows:
        key = tuple(
            sorted(event["event_id"] for event in window)
        )

        if key in seen:
            continue

        seen.add(key)

        incident = correlate_event_window(
            user_id, window
        )

        if incident is not None:
            incidents.append(incident)

    return incidents


# ==================================================
# Run Correlation
# ==================================================



if __name__ == '__main__':
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Unified event file not found: {INPUT_FILE.resolve()}"
        )

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        events = json.load(file)

    print("\nUnified events loaded successfully.")
    print("Total events:", len(events))


    # ==================================================
    # Convert Timestamp and Sort Events
    # ==================================================

    for event in events:
        event["_datetime"] = datetime.fromisoformat(event["timestamp"])

    events = sorted(events, key=lambda event: event["_datetime"])


    # ==================================================
    # Group Events by User
    # ==================================================

    events_by_user = {}
    for event in events:
        user_id = event["user_id"]
        if user_id not in events_by_user:
            events_by_user[user_id] = []
        events_by_user[user_id].append(event)

    print("Unique users:", len(events_by_user))


    # ==================================================
    # Correlation Function
    # ==================================================

    correlated_incidents = []
    for user_id, user_events in events_by_user.items():
        incidents = correlate_user_events(user_id, user_events)
        correlated_incidents.extend(incidents)

    # Remove internal timestamp objects from source events
    for event in events:
        event.pop("_datetime", None)


    # ==================================================
    # Print Results
    # ==================================================

    print("\n================================")
    print("Event Correlation Results")
    print("================================")
    print("\nCorrelated Incidents:", len(correlated_incidents))

    if correlated_incidents:
        for incident in correlated_incidents:
            print("\n--------------------------------")
            print("Incident ID:", incident["incident_id"])
            print("User:", incident["user_id"])
            print("Event Count:", incident["event_count"])
            print("Event Types:", incident["event_types"])
            print("Duration:", incident["duration_minutes"], "minutes")
            print("Attack Pattern:", incident["attack_pattern"])
            print("Correlation Level:", incident["correlation_level"])
            print("Average ML Probability:", incident["average_ml_probability"])
            print("Maximum ML Probability:", incident["max_ml_probability"])
    else:
        print("\nNo correlated incidents detected.")


    # ==================================================
    # Save JSON
    # ==================================================

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(correlated_incidents, file, indent=4, ensure_ascii=False)


    # ==================================================
    # Save CSV Summary
    # ==================================================

    csv_records = []
    for incident in correlated_incidents:
        csv_records.append({
            "incident_id": incident["incident_id"],
            "user_id": incident["user_id"],
            "start_time": incident["start_time"],
            "end_time": incident["end_time"],
            "duration_minutes": incident["duration_minutes"],
            "event_count": incident["event_count"],
            "event_types": ",".join(incident["event_types"]),
            "attack_pattern": incident["attack_pattern"],
            "correlation_level": incident["correlation_level"],
            "average_ml_probability": incident["average_ml_probability"],
            "max_ml_probability": incident["max_ml_probability"],
        })

    incident_df = pd.DataFrame(csv_records)
    incident_df.to_csv(CSV_OUTPUT_FILE, index=False)

    print("\nCorrelated incidents JSON saved in:")
    print(OUTPUT_FILE)
    print("\nCorrelated incidents CSV saved in:")
    print(CSV_OUTPUT_FILE)
