from pathlib import Path
import sqlite3
import hashlib

import src.correlation.unified_event_store as store
import src.correlation.incident_lifecycle as lifecycle
import src.correlation.case_alert_manager as alerts

test_dir = Path(
    r"C:\Users\pc\AppData\Local\Temp\financial_missing_alert_xkycooer"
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

    assert temporary.is_file(), f"Missing test database: {filename}"
    assert original != temporary

    original_hashes[filename] = (
        original,
        hashlib.sha256(original.read_bytes()).hexdigest(),
    )

    module.DB_PATH = temporary

from src.correlation.event_pipeline import recover_persisted_incidents

user_id = "case_alert_pipeline_test_001"
incident_id = "93b18e9a-ec95-50fd-b4de-e92c6c8a100d"
alert_db = test_dir / "case_alerts.db"

def get_alerts():
    with sqlite3.connect(alert_db) as conn:
        return conn.execute("""
            SELECT alert_type, correlation_level
            FROM case_alert_history
            WHERE incident_id = ?
        """, (incident_id,)).fetchall()

print("=== MISSING ALERT RECOVERY RETEST ===")

before = get_alerts()
print("Before recovery:", before)

assert len(before) == 0, "Test alert is not missing"

first = recover_persisted_incidents(user_id)
after_first = get_alerts()

print("First recovery results:", first["alert_results"])
print("After first recovery:", after_first)

assert len(after_first) == 1, "Missing alert was not restored"
assert after_first[0][0] == "RECOVERED_HISTORY"
assert first["alert_results"][0]["status"] == "HISTORY_REPAIRED"

second = recover_persisted_incidents(user_id)
after_second = get_alerts()

print("Second recovery results:", second["alert_results"])
print("After second recovery:", after_second)

assert after_second == after_first, "Duplicate alert detected"
assert second["alert_results"][0]["status"] == "ALREADY_RECORDED"

for filename, (path, expected_hash) in original_hashes.items():
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual_hash == expected_hash, (
        f"Original database changed: {filename}"
    )

print("PASS: Missing alert history restored")
print("PASS: Second recovery created no duplicates")
print("PASS: Original databases unchanged")
