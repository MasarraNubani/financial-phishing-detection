from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))

from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
    build_login_history,
)
from src.correlation.event_router import route_event

events = collect_windows_login_events()

logons = sorted(
    [e for e in events if e["event_id"] == 4624],
    key=lambda e: e["timestamp"]
)

if not logons:
    print("No eligible login events found.")
else:
    current = logons[-1]
    user = f'{current["domain"]}\\{current["username"]}'

    history = [
        item
        for item in build_login_history(events)
        if item["datetime"] < current["timestamp"]
    ]

    incoming_event = {
        "event_type": "login",
        "user_id": user,
        "pc": current["domain"],
        "event_time": current["timestamp"],
        "history": history,
        "source_system": "windows_security",
        "source_event_id": (
            f'{current["domain"]}:Security:{current["record_id"]}'
        ),
    }

    results = route_event(incoming_event)

    print("=== WINDOWS TO EVENT ROUTER TEST ===")
    print("Source Event:", incoming_event["source_event_id"])
    print("History Events:", len(history))

    for event in results:
        data = event.to_dict()
        print("Unified Event ID:", data["event_id"])
        print("Event Type:", data["event_type"])
        print("ML Prediction:", data["ml_prediction"])
        print("ML Probability:", data["ml_probability"])
        print("Severity:", data["severity"])
