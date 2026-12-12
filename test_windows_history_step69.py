from src.data_sources.windows_checkpoint import get_checkpoint
from src.data_sources.windows_login_collector import collect_windows_login_events
from src.data_sources.windows_pipeline_adapter import prepare_windows_login_event

checkpoint = get_checkpoint("windows_login")

batch = collect_windows_login_events(
    max_events=5,
    after_record_id=checkpoint,
    oldest_first=True,
)

history_events = collect_windows_login_events(
    max_events=1000,
    oldest_first=False,
)

events_by_id = {
    event["record_id"]: event
    for event in history_events + batch
}

all_events = sorted(
    events_by_id.values(),
    key=lambda event: event["record_id"],
)

login = next(
    event for event in batch
    if event["event_id"] == 4624
)

prepared = prepare_windows_login_event(login, all_events)
history = prepared["history"]

print("=== WINDOWS LOGIN HISTORY TEST ===")
print("Checkpoint:", checkpoint)
print("Current login RecordId:", login["record_id"])
print("User:", prepared["user_id"])
print("History records:", len(history))

if history:
    print("Oldest history:", history[0]["datetime"])
    print("Newest history:", history[-1]["datetime"])

assert all(
    item["source_event_id"] < login["record_id"]
    for item in history
), "History contains current or future events"

print("PASS: History contains only earlier events")
print("PASS: Event prepared for ML")
print("No database changes made")
