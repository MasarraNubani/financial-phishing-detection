from pathlib import Path
import sqlite3
import tempfile
import hashlib

import src.correlation.unified_event_store as store
import src.correlation.incident_lifecycle as lifecycle
import src.correlation.case_alert_manager as alerts

source_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

test_dir = Path(
    tempfile.mkdtemp(prefix="financial_missing_alert_")
).resolve()

modules = [
    (store, "unified_events.db"),
    (lifecycle, "incident_lifecycle.db"),
    (alerts, "case_alerts.db"),
]

originals = {}

for module, filename in modules:
    original = Path(module.DB_PATH).resolve()
    source = source_dir / filename
    target = test_dir / filename

    assert source.is_file()
    assert original != target
    assert source != target

    originals[filename] = (
        original,
        hashlib.sha256(original.read_bytes()).hexdigest()
    )

    with sqlite3.connect(source) as src:
        with sqlite3.connect(target) as dst:
            src.backup(dst)

    module.DB_PATH = target

from src.correlation.event_pipeline import recover_persisted_incidents

incident_id = "93b18e9a-ec95-50fd-b4de-e92c6c8a100d"
user_id = "case_alert_pipeline_test_001"

alert_db = test_dir / "case_alerts.db"

print("=== MISSING ALERT RECOVERY TEST ===")
print("Temporary directory:", test_dir)

with sqlite3.connect(alert_db) as conn:
    row = conn.execute(
        """
        SELECT case_id, alert_type
        FROM case_alert_history
        WHERE incident_id = ?
        """,
        (incident_id,)
    ).fetchone()

    assert row is not None, "Expected alert not found"

    case_id, original_alert_type = row

    print("Case ID:", case_id)
    print("Original alert type:", original_alert_type)

    conn.execute(
        """
        DELETE FROM case_alert_history
        WHERE incident_id = ?
        """,
        (incident_id,)
    )
    conn.commit()

    missing_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM case_alert_history
        WHERE incident_id = ?
        """,
        (incident_id,)
    ).fetchone()[0]

print("Alert records after simulated failure:", missing_count)
assert missing_count == 0

result = recover_persisted_incidents(user_id)

print("Recovery incidents:", len(result["correlated_incidents"]))
print("Recovery cases:", result["case_results"])
print("Recovery alerts:", result["alert_results"])

with sqlite3.connect(alert_db) as conn:
    restored = conn.execute(
        """
        SELECT alert_type
        FROM case_alert_history
        WHERE incident_id = ?
        """,
        (incident_id,)
    ).fetchall()

print("Alert records after recovery:", len(restored))
print("Restored alert types:", [row[0] for row in restored])

for filename, (path, expected_hash) in originals.items():
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual_hash == expected_hash, (
        f"Original database changed: {filename}"
    )

print("PASS: Original databases unchanged")

if len(restored) == 1:
    print("PASS: Missing alert history restored")
else:
    print("FINDING: Missing alert history was NOT restored")
    print("Recovery logic requires further investigation")

print("Test completed")
