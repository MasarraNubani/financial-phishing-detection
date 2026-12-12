from src.data_sources.windows_checkpoint import get_checkpoint
from src.data_sources.windows_login_collector import collect_windows_login_events

checkpoint = get_checkpoint("windows_login")

recent = collect_windows_login_events(
    max_events=1000,
    oldest_first=False,
)

expanded = collect_windows_login_events(
    max_events=5000,
    oldest_first=False,
)

def previous_history(events):
    return [
        event for event in events
        if event["record_id"] < 2449684
        and event["event_id"] in (4624, 4634)
    ]

recent_history = previous_history(recent)
expanded_history = previous_history(expanded)

print("=== HISTORY COVERAGE TEST ===")
print("Checkpoint:", checkpoint)
print("Recent collection:", len(recent))
print("Expanded collection:", len(expanded))
print("History with 1000 limit:", len(recent_history))
print("History with 5000 limit:", len(expanded_history))

if len(expanded_history) > len(recent_history):
    print("WARNING: The 1000-event limit truncates history")
else:
    print("PASS: No additional history found with expanded limit")

print("No database changes made")
