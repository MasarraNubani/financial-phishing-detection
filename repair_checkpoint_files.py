from pathlib import Path

module_path = Path("src/data_sources/windows_checkpoint.py")

module_code = '''import sqlite3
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
'''

test_code = '''import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from src.data_sources.windows_checkpoint import (
    get_checkpoint,
    save_checkpoint,
)

with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_checkpoints.db"

    with closing(sqlite3.connect(test_db)) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE collector_checkpoints (
                    collector_name TEXT PRIMARY KEY,
                    last_record_id INTEGER NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

    assert get_checkpoint("windows_login", test_db) is None

    save_checkpoint("windows_login", 100, test_db)
    assert get_checkpoint("windows_login", test_db) == 100

    save_checkpoint("windows_login", 90, test_db)
    assert get_checkpoint("windows_login", test_db) == 100

    save_checkpoint("windows_login", 150, test_db)
    assert get_checkpoint("windows_login", test_db) == 150

    print("=== CHECKPOINT MANAGER TEST ===")
    print("Initial checkpoint: None")
    print("Saved checkpoint: 100")
    print("Older checkpoint rejected: 90")
    print("Updated checkpoint: 150")
    print("PASS: Checkpoint manager works")

print("PASS: Temporary database closed and cleaned up")
'''

test_path = Path("test_windows_checkpoint_manager.py")

compile(module_code, str(module_path), "exec")
compile(test_code, str(test_path), "exec")

module_path.write_text(module_code, encoding="utf-8")
test_path.write_text(test_code, encoding="utf-8")

print("PASS: Both files repaired")
