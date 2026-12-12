import json
import sqlite3
import tempfile
from pathlib import Path

import src.correlation.incident_lifecycle as lifecycle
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

assert len(events) == 4, "Expected four test events"

stages = [
    correlate_event_window(user_id, events[:size])
    for size in (2, 3, 4)
]

assert all(stages), "Failed to reconstruct all stages"

original_db_path = lifecycle.DB_PATH

with tempfile.TemporaryDirectory(
    prefix="financial_historical_recovery_"
) as temp:
    lifecycle.DB_PATH = Path(temp) / "incident_lifecycle.db"

    try:
        print("=== HISTORICAL CASE RECOVERY TEST ===")

        first_results = [
            lifecycle.register_or_update_case(incident)
            for incident in stages
        ]

        print("First pass:", first_results)

        second_results = [
            lifecycle.register_or_update_case(incident)
            for incident in stages
        ]

        print("Second pass:", second_results)

        from contextlib import closing
        with closing(sqlite3.connect(lifecycle.DB_PATH)) as conn:
            cases = conn.execute("""
                SELECT case_id, current_incident_id,
                       current_pattern, current_level
                FROM incident_cases
                WHERE user_id = ?
            """, (user_id,)).fetchall()

            history = conn.execute("""
                SELECT incident_id, attack_pattern,
                       correlation_level
                FROM incident_history
                ORDER BY id
            """).fetchall()

        print("Cases:", cases)
        print("History count:", len(history))

        for record in history:
            print("History:", record)

        assert len(cases) == 1, "Expected one case"
        assert len(history) == 3, "Expected three history records"

        assert cases[0][1] == stages[-1]["incident_id"]
        assert cases[0][3] == "CRITICAL"

        assert len({
            result["case_id"]
            for result in first_results
        }) == 1

        assert all(
            result["status"] == "ALREADY_RECORDED"
            for result in second_results
        )

        print("PASS: All three stages restored")
        print("PASS: One case links all stages")
        print("PASS: Final severity remains CRITICAL")
        print("PASS: Second pass creates no duplicates")

    finally:
        lifecycle.DB_PATH = original_db_path

print("PASS: Original database path restored")
print("No original databases modified")
