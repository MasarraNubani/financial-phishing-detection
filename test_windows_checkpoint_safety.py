import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from src.data_sources.windows_checkpoint import (
    get_checkpoint,
    save_checkpoint,
)


def process_batch_safely(events, process_event, db_path):
    for event in events:
        record_id = event["record_id"]

        completed = process_event(event)

        if completed is not True:
            raise RuntimeError(
                f"Event {record_id} was not completed"
            )

        save_checkpoint("windows_login", record_id, db_path)


with tempfile.TemporaryDirectory() as temp_dir:
    db_path = Path(temp_dir) / "checkpoint_test.db"

    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE collector_checkpoints (
                    collector_name TEXT PRIMARY KEY,
                    last_record_id INTEGER NOT NULL,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

    events = [
        {"record_id": 100},
        {"record_id": 101},
        {"record_id": 102},
    ]

    def simulated_processing(event):
        return event["record_id"] != 102

    try:
        process_batch_safely(
            events,
            simulated_processing,
            db_path,
        )
    except RuntimeError as error:
        print("Expected failure:", error)

    checkpoint = get_checkpoint("windows_login", db_path)

    print("Checkpoint after failure:", checkpoint)

    assert checkpoint == 101

    print("PASS: Failed event did not advance checkpoint")

print("PASS: Temporary database cleaned up")
