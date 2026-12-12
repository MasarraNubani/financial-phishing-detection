from pathlib import Path
import sqlite3
import json

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

db_path = test_dir / "unified_events.db"

assert db_path.is_file(), "Test database not found"

print("=== RECOVERY TEST EVENT INSPECTION ===")

with sqlite3.connect(
    f"file:{db_path.as_posix()}?mode=ro",
    uri=True,
) as conn:
    rows = conn.execute("""
        SELECT user_id, event_data
        FROM security_events
        WHERE user_id LIKE '%test%'
        ORDER BY user_id, timestamp_utc
    """).fetchall()

for user_id, event_json in rows:
    event = json.loads(event_json)

    print(
        "User:", user_id,
        "| Type:", event.get("event_type", event.get("type", "unknown")),
        "| Risk:", event.get("risk_score", "N/A"),
        "| Timestamp:", event.get("timestamp", "N/A"),
    )

print("PASS: Test events inspected")
print("No database changes made")
