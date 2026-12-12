from pathlib import Path
import sys
import json

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
    build_login_history,
)
from src.login.predict_login import predict_login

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
    pc = current["domain"]
    event_time = current["timestamp"]

    history = [
        h for h in build_login_history(events)
        if h["datetime"] < event_time
    ]

    result = predict_login(
        user=user,
        pc=pc,
        event_time=event_time,
        history=history,
    )

    print("=== REAL WINDOWS LOGIN TEST ===")
    print("User:", user)
    print("Computer:", pc)
    print("Event RecordId:", current["record_id"])
    print("Previous history events:", len(history))
    print(json.dumps(result, indent=2, default=str))
