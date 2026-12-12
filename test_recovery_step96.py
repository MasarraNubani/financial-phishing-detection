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
    tempfile.mkdtemp(prefix="financial_missing_case_")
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

user_id = "case_alert_pipeline_test_001"

case_db = test_dir / "incident_lifecycle.db"
alert_db = test_dir / "case_alerts.db"

print("=== MISSING CASE RECOVERY TEST ===")
print("Temporary directory:", test_dir)

with sqlite3.connect(case_db) as conn:
    case_ids = [
        row[0] for row in conn.execute(
            "SELECT case_id FROM incident_cases WHERE user_id = ?",
            (user_id,)
        ).fetchall()
    ]

print("Existing case IDs:", case_ids)
assert case_ids, "Expected test case not found"

with sqlite3.connect(alert_db) as conn:
    for case_id in case_ids:
        conn.execute(
            "DELETE FROM case_alert_history WHERE case_id = ?",
            (case_id,)
        )
        conn.execute(
            "DELETE FROM case_alert_state WHERE case_id = ?",
            (case_id,)
        )
    conn.commit()

with sqlite3.connect(case_db) as conn:
    for case_id in case_ids:
        conn.execute(
            "DELETE FROM incident_history WHERE case_id = ?",
            (case_id,)
        )
        conn.execute(
            "DELETE FROM incident_cases WHERE case_id = ?",
            (case_id,)
        )
    conn.commit()

print("Simulated failure: Case and alert records removed from copies")

first = recover_persisted_incidents(user_id)

print("First recovery incidents:", len(first["correlated_incidents"]))
print("First recovery cases:", first["case_results"])
print("First recovery alerts:", first["alert_results"])

with sqlite3.connect(case_db) as conn:
    case_count_first = conn.execute(
        "SELECT COUNT(*) FROM incident_cases WHERE user_id = ?",
        (user_id,)
    ).fetchone()[0]

with sqlite3.connect(alert_db) as conn:
    alert_count_first = conn.execute(
        "SELECT COUNT(*) FROM case_alert_state WHERE user_id = ?",
        (user_id,)
    ).fetchone()[0]

print("Cases after first recovery:", case_count_first)
print("Alert states after first recovery:", alert_count_first)

second = recover_persisted_incidents(user_id)

with sqlite3.connect(case_db) as conn:
    case_count_second = conn.execute(
        "SELECT COUNT(*) FROM incident_cases WHERE user_id = ?",
        (user_id,)
    ).fetchone()[0]

with sqlite3.connect(alert_db) as conn:
    alert_count_second = conn.execute(
        "SELECT COUNT(*) FROM case_alert_state WHERE user_id = ?",
        (user_id,)
    ).fetchone()[0]

print("Second recovery cases:", second["case_results"])
print("Second recovery alerts:", second["alert_results"])
print("Cases after second recovery:", case_count_second)
print("Alert states after second recovery:", alert_count_second)

assert case_count_first >= 1, "Case was not restored"
assert alert_count_first >= 1, "Alert state was not restored"

assert case_count_first == case_count_second, (
    "Duplicate cases detected"
)
assert alert_count_first == alert_count_second, (
    "Duplicate alert states detected"
)

for filename, (path, expected_hash) in originals.items():
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_hash, (
        f"Original database changed: {filename}"
    )

print("PASS: Missing case restored")
print("PASS: Alert state restored")
print("PASS: No duplicate cases or alert states")
print("PASS: Original databases unchanged")
