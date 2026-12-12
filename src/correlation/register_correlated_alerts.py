
import json
from pathlib import Path

from src.correlation.alert_registry import register_alert


INCIDENTS_PATH = Path(
    "data/unified/correlated_incidents_v5_test.json"
)


def main():
    if not INCIDENTS_PATH.exists():
        raise FileNotFoundError(
            f"Incidents file not found: {INCIDENTS_PATH}"
        )

    incidents = json.loads(
        INCIDENTS_PATH.read_text(encoding="utf-8")
    )

    print("TOTAL INCIDENTS:", len(incidents))

    new_count = 0
    existing_count = 0

    for incident in incidents:
        status = register_alert(
            incident_id=incident["incident_id"],
            user_id=incident["user_id"],
            attack_pattern=incident["attack_pattern"],
            level=incident["correlation_level"]
        )

        print(
            "INCIDENT:",
            incident["incident_id"],
            "| STATUS:",
            status
        )

        if status == "NEW":
            new_count += 1
        else:
            existing_count += 1

    print("NEW ALERT RECORDS:", new_count)
    print("ALREADY RECORDED:", existing_count)


if __name__ == "__main__":
    main()
