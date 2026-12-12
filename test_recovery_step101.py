import json
from src.correlation.unified_event_store import connect
from src.correlation.event_pipeline import normalize_timestamp
from src.correlation.correlation_engine_v5 import correlate_event_window

user_id = "case_alert_pipeline_test_001"

with connect() as conn:
    rows = conn.execute("""
        SELECT event_data
        FROM security_events
        WHERE user_id = ?
        ORDER BY timestamp_utc ASC
    """, (user_id,)).fetchall()

events = [json.loads(row["event_data"]) for row in rows]

for event in events:
    event["_datetime"] = normalize_timestamp(event["timestamp"])

events.sort(key=lambda event: event["_datetime"])

print("=== HISTORICAL ATTACK STAGES TEST ===")
print("Stored events:", len(events))

for index in range(2, len(events) + 1):
    window = events[:index]

    incident = correlate_event_window(user_id, window)

    print("\nStage:", index)
    print("Event types:", [e["event_type"] for e in window])

    if incident is None:
        print("No incident")
        continue

    print("Incident ID:", incident["incident_id"])
    print("Attack pattern:", incident["attack_pattern"])
    print("Correlation level:", incident["correlation_level"])
    print("Event count:", incident["event_count"])

print("\nPASS: Historical stages inspected")
print("No database changes made")
