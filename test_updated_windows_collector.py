from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
)

events = collect_windows_login_events(
    max_events=5,
    after_record_id=2449304,
    oldest_first=True,
)

print("=== UPDATED WINDOWS COLLECTOR TEST ===")
print("Collected events:", len(events))

for event in events:
    print(
        event["record_id"],
        event["event_id"],
        event["username"],
        event["timestamp"],
    )

assert len(events) == 5, "Expected five available events"

ids = [event["record_id"] for event in events]

assert ids == sorted(ids), "Events are not in ascending order"
assert all(i > 2449304 for i in ids), "Old events were returned"
assert all(e["username"] == "pc" for e in events), "Unexpected username"
assert all(
    e["domain"] == "DESKTOP-7UJ59TD"
    for e in events
), "Unexpected domain"

print("PASS: RecordId filtering works")
print("PASS: Chronological ordering works")
print("PASS: User filtering works")
print("PASS: Updated Windows Collector ready")
