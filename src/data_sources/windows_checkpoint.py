import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT_DB = Path("data/runtime/unified_events.db")


def get_checkpoint(collector_name, db_path=DEFAULT_DB):
    if not isinstance(collector_name, str) or not collector_name.strip():
        raise ValueError("collector_name must be a non-empty string")

    with closing(sqlite3.connect(db_path)) as conn:
        row = conn.execute(
            """
            SELECT last_record_id
            FROM collector_checkpoints
            WHERE collector_name = ?
            """,
            (collector_name.strip(),),
        ).fetchone()

    return row[0] if row else None


def save_checkpoint(collector_name, record_id, db_path=DEFAULT_DB):
    if not isinstance(collector_name, str) or not collector_name.strip():
        raise ValueError("collector_name must be a non-empty string")

    if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id < 0:
        raise ValueError("record_id must be a non-negative integer")

    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO collector_checkpoints
                    (collector_name, last_record_id)
                VALUES (?, ?)
                ON CONFLICT(collector_name)
                DO UPDATE SET
                    last_record_id = excluded.last_record_id,
                    updated_at = CURRENT_TIMESTAMP
                WHERE excluded.last_record_id >
                      collector_checkpoints.last_record_id
                """,
                (collector_name.strip(), record_id),
            )
