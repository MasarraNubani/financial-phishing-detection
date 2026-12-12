from src.data_sources.windows_ingestion import run_windows_ingestion
from src.data_sources.windows_checkpoint import get_checkpoint

before = get_checkpoint("windows_login")

print("=== UPDATED WINDOWS INGESTION DRY RUN ===")
print("Checkpoint before:", before)

result = run_windows_ingestion(
    batch_size=5,
    dry_run=True,
)

for key, value in result.items():
    print(f"{key}: {value}")

after = get_checkpoint("windows_login")
print("Checkpoint after:", after)

assert result["starting_checkpoint"] == before
assert result["ending_checkpoint"] == before
assert before == after
assert result["batch_size"] == 5
assert result["login_events"] == 3
assert result["history_only_events"] == 2

print("PASS: Direct checkpoint ingestion works")
print("PASS: Event classification works")
print("PASS: Checkpoint unchanged")
print("PASS: Dry run completed successfully")
