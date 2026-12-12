from pathlib import Path

path = Path("src/data_sources/windows_ingestion.py")

code = '''from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
)
from src.data_sources.windows_pipeline_adapter import (
    prepare_windows_login_event,
)
from src.data_sources.windows_checkpoint import (
    get_checkpoint,
    save_checkpoint,
)
from src.correlation.event_pipeline import (
    process_events_persistent,
)
from src.correlation.unified_event_store import (
    get_source_event_status,
)


COLLECTOR_NAME = "windows_login"
SOURCE_SYSTEM = "windows_security"


def run_windows_ingestion(batch_size=5, dry_run=True):
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer")

    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")

    checkpoint = get_checkpoint(COLLECTOR_NAME)
    starting_checkpoint = checkpoint

    # Read the available history window before selecting a batch.
    all_events = collect_windows_login_events(
        max_events=1000,
        oldest_first=True,
    )

    pending = [
        event for event in all_events
        if checkpoint is None or event["record_id"] > checkpoint
    ]

    pending.sort(key=lambda event: event["record_id"])
    batch = pending[:batch_size]

    processed_logins = 0
    history_only = 0

    for event in batch:
        record_id = event["record_id"]

        if event["event_id"] == 4624:
            prepared = prepare_windows_login_event(
                event, all_events
            )

            if not dry_run:
                process_events_persistent([prepared])

                status = get_source_event_status(
                    prepared["source_system"],
                    prepared["source_event_id"],
                )

                if status != "COMPLETED":
                    raise RuntimeError(
                        f"Event {record_id} not completed: {status}"
                    )

            processed_logins += 1
        else:
            # Logoff records contribute to history but are not ML inputs.
            history_only += 1

        if not dry_run:
            save_checkpoint(COLLECTOR_NAME, record_id)

    return {
        "dry_run": dry_run,
        "starting_checkpoint": starting_checkpoint,
        "batch_size": len(batch),
        "login_events": processed_logins,
        "history_only_events": history_only,
        "ending_checkpoint": (
            get_checkpoint(COLLECTOR_NAME)
            if not dry_run else starting_checkpoint
        ),
    }
'''

compile(code, str(path), "exec")
path.write_text(code, encoding="utf-8")

print("=== WINDOWS INGESTION SETUP ===")
print("Created:", path)
print("Default mode: dry_run=True")
print("PASS: Ingestion module created without processing events")
