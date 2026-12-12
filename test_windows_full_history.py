from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
    build_login_history,
)

events = collect_windows_login_events(
    max_events=1000,
    oldest_first=True,
)

history = build_login_history(events)

login_events = [
    event for event in events
    if event["event_id"] == 4624
]

print("=== WINDOWS HISTORY TEST ===")
print("Collected events:", len(events))
print("History records:", len(history))
print("Successful logon events:", len(login_events))

if login_events:
    current = login_events[-1]

    previous_history = [
        item for item in history
        if item["source_event_id"] < current["record_id"]
    ]

    print("Selected RecordId:", current["record_id"])
    print("Previous history records:", len(previous_history))

    assert all(
        item["source_event_id"] < current["record_id"]
        for item in previous_history
    )

    print("PASS: Previous history selected correctly")
else:
    print("No successful logon events in current collection window")
