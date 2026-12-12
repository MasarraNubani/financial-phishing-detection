from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))

from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
    build_login_history,
)
from src.correlation.event_pipeline import process_events_persistent

events = collect_windows_login_events()

logons = sorted(
    [event for event in events if event["event_id"] == 4624],
    key=lambda event: event["timestamp"],
)

if not logons:
    print("No eligible Windows login events found.")
else:
    current = logons[-1]

    history = [
        event
        for event in build_login_history(events)
        if event["datetime"] < current["timestamp"]
    ]

    incoming_event = {
        "event_type": "login",
        "user_id": f'{current["domain"]}\\{current["username"]}',
        "pc": current["domain"],
        "event_time": current["timestamp"],
        "history": history,
        "source_system": "windows_security",
        "source_event_id": (
            f'{current["domain"]}:Security:{current["record_id"]}'
        ),
    }

    result = process_events_persistent([incoming_event])

    print("=== WINDOWS PERSISTENT PIPELINE TEST ===")
    print("Source Event:", incoming_event["source_event_id"])
    print("New Unified Events:", len(result["unified_events"]))
    print("Correlated Incidents:", len(result["correlated_incidents"]))
    print("Case Results:", len(result["case_results"]))
    print("Alert Results:", len(result["alert_results"]))

    for event in result["unified_events"]:
        print("Prediction:", event["ml_prediction"])
        print("Probability:", event["ml_probability"])
        print("Severity:", event["severity"])
