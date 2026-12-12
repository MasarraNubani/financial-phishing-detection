import sqlite3
from contextlib import closing
from pathlib import Path

db_path = Path("data/runtime/unified_events.db")

with closing(sqlite3.connect(db_path)) as conn:
    checkpoint = conn.execute("""
        SELECT last_record_id
        FROM collector_checkpoints
        WHERE collector_name = 'windows_login'
    """).fetchone()

    events = conn.execute("""
        SELECT source_event_id, status
        FROM source_event_registry
        WHERE source_system = 'windows_security'
        ORDER BY source_event_id
    """).fetchall()

print("=== WINDOWS PERSISTENCE VERIFICATION ===")
print("Saved checkpoint:", checkpoint[0] if checkpoint else None)
print("Registered Windows events:", len(events))

for source_id, status in events:
    print(source_id, "->", status)

assert checkpoint is not None
assert checkpoint[0] == 2445445

expected_ids = {
    "DESKTOP-7UJ59TD:Security:2443392",
    "DESKTOP-7UJ59TD:Security:2444115",
    "DESKTOP-7UJ59TD:Security:2445445",
}

completed_ids = {
    source_id
    for source_id, status in events
    if status == "COMPLETED"
}

assert expected_ids.issubset(completed_ids), (
    "One or more login events are not COMPLETED"
)

print("PASS: Checkpoint persisted")
print("PASS: All three login events COMPLETED")
