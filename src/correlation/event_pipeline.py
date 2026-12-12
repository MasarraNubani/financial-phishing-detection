from src.correlation.event_router import get_source_identity
from src.correlation.unified_event_store import (
    claim_source_event,
    retry_source_event,
    save_security_events_with_lease,
)
from collections import defaultdict
from datetime import datetime

from src.correlation.event_router import route_event
from src.correlation.correlation_engine_v5 import correlate_user_events


def process_events(incoming_events):
    """Route incoming events and correlate their model results."""

    if not isinstance(incoming_events, list):
        raise TypeError("incoming_events must be a list")

    unified_events = []

    for incoming_event in incoming_events:
        unified_events.extend(route_event(incoming_event))

    events_by_user = defaultdict(list)

    for event in unified_events:
        event_data = event.to_dict()
        event_data["_datetime"] = datetime.fromisoformat(
            event_data["timestamp"].replace("Z", "+00:00")
        )
        events_by_user[event_data["user_id"]].append(event_data)

    correlated_incidents = []

    for user_id, user_events in events_by_user.items():
        incidents = correlate_user_events(user_id, user_events)
        correlated_incidents.extend(incidents)

    for user_events in events_by_user.values():
        for event in user_events:
            event.pop("_datetime", None)

    return {
        "unified_events": [event.to_dict() for event in unified_events],
        "correlated_incidents": correlated_incidents,
    }


from datetime import timedelta, timezone
from src.correlation.unified_event_store import (
    save_security_event,
    get_user_events,
    normalize_timestamp,
)


def process_events_persistent(incoming_events):
    """Persist detected events and correlate across separate batches."""
    if not isinstance(incoming_events, list):
        raise TypeError("incoming_events must be a list")

    new_events = []

    for incoming_event in incoming_events:
        identity = get_source_identity(incoming_event)

        if identity is None:
            routed_events = route_event(incoming_event)
            for event in routed_events:
                event_data = event.to_dict()
                if save_security_event(event_data):
                    new_events.append(event_data)
            continue

        source_system, source_event_id = identity
        lease_token = claim_source_event(source_system, source_event_id)

        if lease_token is None:
            lease_token = retry_source_event(
                source_system, source_event_id, timeout_seconds=300
            )

        if lease_token is None:
            continue

        routed_events = route_event(incoming_event)
        event_data_list = [event.to_dict() for event in routed_events]

        if event_data_list and save_security_events_with_lease(
            source_system, source_event_id, lease_token, event_data_list
        ):
            new_events.extend(event_data_list)

    events_by_user = defaultdict(list)

    for event in new_events:
        events_by_user[event["user_id"]].append(event)

    correlated_incidents = []
    seen_incident_ids = set()

    for user_id, user_new_events in events_by_user.items():
        for new_event in user_new_events:
            event_time = normalize_timestamp(new_event["timestamp"])

            window_start = event_time - timedelta(minutes=60)
            window_end = event_time + timedelta(minutes=60)

            stored_events = get_user_events(
                user_id,
                window_start.isoformat(),
                window_end.isoformat(),
            )

            for stored_event in stored_events:
                stored_event["_datetime"] = normalize_timestamp(
                    stored_event["timestamp"]
                )

            incidents = correlate_user_events(user_id, stored_events)

            for incident in incidents:
                if incident["incident_id"] not in seen_incident_ids:
                    correlated_incidents.append(incident)
                    seen_incident_ids.add(incident["incident_id"])

    from src.correlation.incident_lifecycle import register_or_update_case
    from src.correlation.case_alert_manager import register_case_alert

    case_results = []

    for incident in correlated_incidents:
        case_result = register_or_update_case(incident)

        case_results.append({
            "incident_id": incident["incident_id"],
            "case_id": case_result["case_id"],
            "status": case_result["status"],
        })

    alert_results = []

    case_ids_by_incident = {
        item["incident_id"]: item["case_id"]
        for item in case_results
    }

    for incident in correlated_incidents:
        case_id = case_ids_by_incident[incident["incident_id"]]

        alert_result = register_case_alert(
            case_id=case_id,
            incident=incident,
        )

        alert_results.append(alert_result)

    return {
        "unified_events": new_events,
        "correlated_incidents": correlated_incidents,
        "case_results": case_results,
        "alert_results": alert_results,
    }


def recover_persisted_incidents(user_id):
    """
    Rebuild incidents from stored events without rerunning ML models.
    Reconcile cases and alerts using their existing deduplication.
    """
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string")

    from src.correlation.unified_event_store import connect
    from src.correlation.incident_lifecycle import register_or_update_case
    from src.correlation.case_alert_manager import register_case_alert
    import json

    user_id = user_id.strip()

    with connect() as conn:
        rows = conn.execute("""
            SELECT event_data
            FROM security_events
            WHERE user_id = ?
            ORDER BY timestamp_utc ASC
        """, (user_id,)).fetchall()

    stored_events = [json.loads(row["event_data"]) for row in rows]

    for event in stored_events:
        event["_datetime"] = normalize_timestamp(event["timestamp"])

    correlated_incidents = correlate_user_events(user_id, stored_events)

    case_results = []
    alert_results = []

    for incident in correlated_incidents:
        case_result = register_or_update_case(incident)

        case_results.append({
            "incident_id": incident["incident_id"],
            "case_id": case_result["case_id"],
            "status": case_result["status"],
        })

        alert_result = register_case_alert(
            case_id=case_result["case_id"],
            incident=incident,
        )

        alert_results.append(alert_result)

    return {
        "user_id": user_id,
        "stored_event_count": len(stored_events),
        "correlated_incidents": correlated_incidents,
        "case_results": case_results,
        "alert_results": alert_results,
    }
