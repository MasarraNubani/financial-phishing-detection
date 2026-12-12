from src.data_sources.windows_login_collector import (
    collect_windows_login_events,
    windows_login_target,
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


def run_windows_ingestion(batch_size=5, dry_run=True, *, linked_user_id=None):
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer")

    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")

    username, domain = windows_login_target()
    collector_name = COLLECTOR_NAME
    if (username.casefold(), domain.casefold()) != ("pc", "desktop-7uj59td"):
        collector_name = f"{COLLECTOR_NAME}:{domain.casefold()}\\{username.casefold()}"

    checkpoint = get_checkpoint(collector_name)
    starting_checkpoint = checkpoint

    # Read pending events directly after the saved checkpoint.
    batch = collect_windows_login_events(
        max_events=batch_size,
        after_record_id=checkpoint,
        oldest_first=True,
    )

    # Read available historical events for ML feature preparation.
    history_events = collect_windows_login_events(
        max_events=1000,
        oldest_first=False,
    )

    # Include the current batch and remove duplicate records.
    events_by_id = {
        event["record_id"]: event
        for event in history_events + batch
    }

    all_events = sorted(
        events_by_id.values(),
        key=lambda event: event["record_id"],
    )

    processed_logins = 0
    history_only = 0

    for event in batch:
        record_id = event["record_id"]

        if event["event_id"] == 4624:
            prepared = prepare_windows_login_event(
                event, all_events
            )
            if linked_user_id is not None:
                original_user = prepared["user_id"].casefold()
                prepared["user_id"] = linked_user_id
                for entry in prepared["history"]:
                    if entry["user"].casefold() == original_user:
                        entry["user"] = linked_user_id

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
            save_checkpoint(collector_name, record_id)

    return {
        "dry_run": dry_run,
        "starting_checkpoint": starting_checkpoint,
        "batch_size": len(batch),
        "login_events": processed_logins,
        "history_only_events": history_only,
        "ending_checkpoint": (
            get_checkpoint(collector_name)
            if not dry_run else starting_checkpoint
        ),
    }
