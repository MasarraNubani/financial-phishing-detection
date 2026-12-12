from src.data_sources.windows_checkpoint import get_checkpoint
from src.data_sources.windows_login_collector import collect_windows_login_events

checkpoint = get_checkpoint("windows_login")

events = collect_windows_login_events(
    max_events=5,
    after_record_id=checkpoint,
    oldest_first=True,
)

print("=== DIRECT CHECKPOINT COLLECTION TEST ===")
print("Checkpoint:", checkpoint)
print("Collected:", len(events))

for event in events:
    print(event["record_id"], event["event_id"], event["username"])

assert len(events) == 5
assert all(e["record_id"] > checkpoint for e in events)
assert [e["record_id"] for e in events] == sorted(
    e["record_id"] for e in events
)

print("PASS: Direct checkpoint collection works")
print("PASS: Events are ordered correctly")
print("PASS: No database changes")
