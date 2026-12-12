from pathlib import Path

adapter_path = Path("src/data_sources/windows_pipeline_adapter.py")

adapter_code = '''from src.data_sources.windows_login_collector import build_login_history


def prepare_windows_login_event(current, all_events):
    if current["event_id"] != 4624:
        raise ValueError("Only Event ID 4624 can be routed to login XGBoost")

    record_id = current["record_id"]

    previous_events = [
        event for event in all_events
        if event["record_id"] < record_id
    ]

    history = build_login_history(previous_events)

    return {
        "event_type": "login",
        "user_id": f'{current["domain"]}\\\\{current["username"]}',
        "pc": current["domain"],
        "event_time": current["timestamp"],
        "history": history,
        "source_system": "windows_security",
        "source_event_id": (
            f'{current["domain"]}:Security:{record_id}'
        ),
    }
'''

compile(adapter_code, str(adapter_path), "exec")
adapter_path.write_text(adapter_code, encoding="utf-8")

from src.data_sources.windows_login_collector import collect_windows_login_events
from src.data_sources.windows_pipeline_adapter import prepare_windows_login_event

events = collect_windows_login_events(
    max_events=1000,
    oldest_first=True,
)

logins = [e for e in events if e["event_id"] == 4624]

if not logins:
    raise SystemExit("No Windows login events available for testing")

current = logins[-1]
prepared = prepare_windows_login_event(current, events)

assert prepared["event_type"] == "login"
assert prepared["source_system"] == "windows_security"
assert prepared["source_event_id"].endswith(str(current["record_id"]))
assert all(
    h["source_event_id"] < current["record_id"]
    for h in prepared["history"]
)

print("=== WINDOWS ADAPTER TEST ===")
print("Event type:", prepared["event_type"])
print("User:", prepared["user_id"])
print("Source ID:", prepared["source_event_id"])
print("History records:", len(prepared["history"]))
print("PASS: Windows adapter ready")
