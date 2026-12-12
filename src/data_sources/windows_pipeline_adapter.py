from src.data_sources.windows_login_collector import build_login_history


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
        "user_id": f'{current["domain"]}\\{current["username"]}',
        "pc": current["domain"],
        "event_time": current["timestamp"],
        "history": history,
        "source_system": "windows_security",
        "source_event_id": (
            f'{current["domain"]}:Security:{record_id}'
        ),
    }
