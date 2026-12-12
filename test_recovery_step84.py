from pathlib import Path
import sqlite3
import hashlib

import src.correlation.unified_event_store as store
import src.correlation.incident_lifecycle as lifecycle
import src.correlation.case_alert_manager as alerts

test_dir = Path(
    Path("recovery_test_path.txt").read_text(encoding="utf-8").strip()
).resolve()

modules = [
    (store, "unified_events.db"),
    (lifecycle, "incident_lifecycle.db"),
    (alerts, "case_alerts.db"),
]

originals = {}

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

for module, filename in modules:
    original = Path(module.DB_PATH).resolve()
    temporary = (test_dir / filename).resolve()

    assert temporary.is_file()
    assert original != temporary
    assert temporary.parent == test_dir

    originals[filename] = (original, fingerprint(original))
    module.DB_PATH = temporary

from src.correlation.event_pipeline import recover_persisted_incidents

def counts():
    result = {}

    for filename, tables in [
        ("unified_events.db", ["security_events"]),
        ("incident_lifecycle.db", ["incident_cases", "incident_history"]),
        ("case_alerts.db", ["case_alert_state", "case_alert_history"]),
    ]:
        path = test_dir / filename

        with sqlite3.connect(path) as conn:
            for table in tables:
                result[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

    return result

print("=== ISOLATED RECOVERY TEST ===")
print("Test directory:", test_dir)

before = counts()
print("Before:", before)

user_id = "DESKTOP-7UJ59TD\\pc"

result = recover_persisted_incidents(user_id)

after = counts()

print("User:", result["user_id"])
print("Stored events:", result["stored_event_count"])
print("Correlated incidents:", len(result["correlated_incidents"]))
print("Case results:", result["case_results"])
print("Alert results:", result["alert_results"])
print("After:", after)

for filename, (path, original_hash) in originals.items():
    assert fingerprint(path) == original_hash, (
        f"Original database changed: {filename}"
    )

print("PASS: Original database files unchanged")
print("PASS: Recovery executed on test copies only")
