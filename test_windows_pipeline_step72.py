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

all_events = sorted(
    {e["record_id"]: e for e in history_events + batch}.values(),
    key=lambda e: e["record_id"],
)

print("=== WINDOWS PIPELINE PREPARATION TEST ===")

prepared_events = []

for event in batch:
    if event["event_id"] != 4624:
        continue

    prepared = prepare_windows_login_event(event, all_events)
    prepared_events.append(prepared)

    print("RecordId:", event["record_id"])
    print("User:", prepared["user_id"])
    print("Source:", prepared["source_event_id"])
    print("History:", len(prepared["history"]))
    print("---")

    assert prepared["event_type"] == "login"
    assert prepared["source_system"] == "windows_security"
    assert prepared["user_id"] == "DESKTOP-7UJ59TD\\pc"
    assert all(
        h["source_event_id"] < event["record_id"]
        for h in prepared["history"]
    )

assert len(prepared_events) == 3

source_ids = [e["source_event_id"] for e in prepared_events]
assert len(source_ids) == len(set(source_ids))

print("PASS: Three login events prepared")
print("PASS: User identity correct")
print("PASS: Source IDs unique")
print("PASS: History contains only earlier events")
print("No database changes made")
