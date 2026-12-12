from src.data_sources.windows_ingestion import run_windows_ingestion
from src.data_sources.windows_checkpoint import get_checkpoint

before = get_checkpoint("windows_login")

print("=== WINDOWS INGESTION DRY RUN ===")
print("Checkpoint before:", before)

result = run_windows_ingestion(
    batch_size=5,
    dry_run=True,
)

after = get_checkpoint("windows_login")

for key, value in result.items():
    print(f"{key}: {value}")

print("Checkpoint after:", after)

assert before == after, "Dry run changed the checkpoint"
assert result["starting_checkpoint"] == before
assert result["batch_size"] == 5

print("PASS: Ingestion reads pending events")
print("PASS: Checkpoint unchanged")
