from pathlib import Path
import sqlite3

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

incident_id = "93b18e9a-ec95-50fd-b4de-e92c6c8a100d"

print("=== RECOVERY INCIDENT BASELINE ===")
print("Incident ID:", incident_id)

with sqlite3.connect(
    f"file:{(test_dir / 'incident_lifecycle.db').as_posix()}?mode=ro",
    uri=True,
) as conn:
    cases = conn.execute("""
        SELECT case_id, incident_id
        FROM incident_history
        WHERE incident_id = ?
    """, (incident_id,)).fetchall()

with sqlite3.connect(
    f"file:{(test_dir / 'case_alerts.db').as_posix()}?mode=ro",
    uri=True,
) as conn:
    alerts = conn.execute("""
        SELECT case_id, incident_id, alert_type
        FROM case_alert_history
        WHERE incident_id = ?
    """, (incident_id,)).fetchall()

print("Case history records:", len(cases))
for row in cases:
    print("Case:", row)

print("Alert history records:", len(alerts))
for row in alerts:
    print("Alert:", row)

print("PASS: Incident baseline inspected")
print("No database changes made")
