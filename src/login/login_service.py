from threading import RLock

from src.login.predict_login import predict_login
from src.login.event_store import (
    save_event,
    get_history,
    normalize_time,
    event_exists,
)


_LOGIN_LOCK = RLock()


def process_login_event(event_id, user, pc, activity, event_time):
    with _LOGIN_LOCK:
        return _process_login_event_locked(
            event_id, user, pc, activity, event_time
        )


def _process_login_event_locked(event_id, user, pc, activity, event_time):
    """
    Process a login or logoff event.
    """

    if not all([event_id, user, pc]):
        raise ValueError("event_id, user and pc are required")

    if activity not in ("Logon", "Logoff"):
        raise ValueError("Unsupported activity")

    timestamp = normalize_time(event_time)

    if event_exists(event_id):
        return {
            "event_id": event_id,
            "saved": False,
            "status": "DUPLICATE",
            "activity": activity,
            "prediction": None,
        }

    history = get_history(
        user=user,
        before_time=timestamp.isoformat(),
    )

    result = None

    if activity == "Logon":
        result = predict_login(
            user=user,
            pc=pc,
            event_time=timestamp.isoformat(),
            history=history,
        )

    saved = save_event(
        event_id=event_id,
        user=user,
        pc=pc,
        activity=activity,
        event_time=timestamp.isoformat(),
    )

    return {
        "event_id": event_id,
        "saved": saved,
        "status": "PROCESSED" if saved else "DUPLICATE",
        "activity": activity,
        "prediction": result if saved else None,
    }
