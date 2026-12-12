import sqlite3
from pathlib import Path

db_path = Path("data/runtime/unified_events.db")

if not db_path.is_file():
    raise SystemExit("Database not found. No changes made.")

with sqlite3.connect(db_path) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS collector_checkpoints (
            collector_name TEXT PRIMARY KEY,
            last_record_id INTEGER NOT NULL
                CHECK (last_record_id >= 0),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

    rows = conn.execute("""
        SELECT collector_name, last_record_id, updated_at
        FROM collector_checkpoints
    """).fetchall()

print("=== CHECKPOINT TABLE TEST ===")
print("Table: collector_checkpoints")
print("Existing checkpoints:", len(rows))

for row in rows:
    print(row)

print("PASS: Checkpoint table ready")
