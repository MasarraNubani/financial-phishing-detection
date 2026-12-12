from pathlib import Path
import sqlite3
import json

from src.correlation.event_pipeline import (
    correlate_user_events,
    normalize_timestamp,
)

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

db_path = test_dir / "unified_events.db"
assert db_path.is_file(), "Test database not found"

user_id = "case_alert_pipeline_test_001"

with sqlite3.connect(
    f"file:{db_path.as_posix()}?mode=ro",
    uri=True,
) as conn:
    rows = conn.execute(
        """
        SELECT event_data
        FROM security_events
        WHERE user_id = ?
        ORDER BY timestamp_utc ASC
        """,
        (user_id,),
    ).fetchall()

events = [json.loads(row[0]) for row in rows]

for event in events:
    event["_datetime"] = normalize_timestamp(
        event["timestamp"]
    )

incidents = correlate_user_events(user_id, events)

print("=== CORRELATION RECOVERY TEST ===")
print("User:", user_id)
print("Stored events:", len(events))
print("Correlated incidents:", len(incidents))

for incident in incidents:
    print("---")
    print("Incident ID:", incident["incident_id"])
    print("Attack pattern:", incident["attack_pattern"])
    print("Correlation level:", incident["correlation_level"])
    print("Event count:", incident["event_count"])

print("PASS: Correlation inspection completed")
print("No database changes made")
