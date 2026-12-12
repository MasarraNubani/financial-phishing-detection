from pathlib import Path
import sqlite3
import hashlib

import src.correlation.unified_event_store as store
import src.correlation.incident_lifecycle as lifecycle
import src.correlation.case_alert_manager as alerts

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

modules = [
    (store, "unified_events.db"),
    (lifecycle, "incident_lifecycle.db"),
    (alerts, "case_alerts.db"),
]

original_hashes = {}

for module, filename in modules:
    original = Path(module.DB_PATH).resolve()
    temporary = (test_dir / filename).resolve()

    assert temporary.is_file()
    assert original != temporary
    assert temporary.parent == test_dir

    original_hashes[filename] = (
        original,
        hashlib.sha256(original.read_bytes()).hexdigest(),
    )

    module.DB_PATH = temporary

from src.correlation.event_pipeline import recover_persisted_incidents

def counts():
    result = {}

    for filename, tables in [
        ("incident_lifecycle.db", ["incident_cases", "incident_history"]),
        ("case_alerts.db", ["case_alert_state", "case_alert_history"]),
    ]:
        with sqlite3.connect(test_dir / filename) as conn:
            for table in tables:
                result[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

    return result

user_id = "case_alert_pipeline_test_001"

print("=== RECOVERY IDEMPOTENCY TEST ===")
print("User:", user_id)

before = counts()
print("Before:", before)

first = recover_persisted_incidents(user_id)
after_first = counts()

print("First recovery incidents:", len(first["correlated_incidents"]))
print("First recovery cases:", first["case_results"])
print("First recovery alerts:", first["alert_results"])
print("After first:", after_first)

second = recover_persisted_incidents(user_id)
after_second = counts()

print("Second recovery incidents:", len(second["correlated_incidents"]))
print("Second recovery cases:", second["case_results"])
print("Second recovery alerts:", second["alert_results"])
print("After second:", after_second)

assert len(first["correlated_incidents"]) == 1
assert len(second["correlated_incidents"]) == 1

assert after_first == after_second, (
    "Duplicate case or alert records detected"
)

for filename, (path, expected_hash) in original_hashes.items():
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual_hash == expected_hash, (
        f"Original database changed: {filename}"
    )

print("PASS: Recovery executed twice")
print("PASS: No duplicate cases or alerts")
print("PASS: Original database files unchanged")
