import sqlite3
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
