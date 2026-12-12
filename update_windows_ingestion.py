from pathlib import Path
import shutil

path = Path("src/data_sources/windows_ingestion.py")
backup = path.with_suffix(".py.bak")

original = path.read_text(encoding="utf-8-sig")

old = """    # Read the available history window before selecting a batch.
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
"""

new = """    # Read pending events directly after the saved checkpoint.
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
"""

if original.count(old) != 1:
    raise SystemExit(
        "Expected code block not found exactly once. No changes made."
    )

updated = original.replace(old, new)

compile(updated, str(path), "exec")

shutil.copy2(path, backup)
path.write_text(updated, encoding="utf-8")

print("=== WINDOWS INGESTION UPDATE ===")
print("Backup:", backup)
print("Updated:", path)
print("PASS: Direct checkpoint collection enabled")
print("PASS: History collection retained")
print("PASS: Python syntax valid")
print("No database changes made")
