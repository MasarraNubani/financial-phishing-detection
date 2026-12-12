from pathlib import Path
import sqlite3

test_dir = Path(
    r"C:\Users\pc\AppData\Local\Temp\financial_missing_case_p6nfnnqh"
).resolve()

user_id = "case_alert_pipeline_test_001"

case_db = test_dir / "incident_lifecycle.db"
alert_db = test_dir / "case_alerts.db"

assert case_db.is_file()
assert alert_db.is_file()

print("=== RECOVERED CASE HISTORY INSPECTION ===")

with sqlite3.connect(
    f"file:{case_db.as_posix()}?mode=ro",
    uri=True
) as conn:
    cases = conn.execute("""
        SELECT case_id, current_incident_id, current_level
        FROM incident_cases
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    print("Recovered cases:", len(cases))

    for case_id, incident_id, level in cases:
        print("\nCase ID:", case_id)
        print("Current incident:", incident_id)
        print("Current level:", level)

        history = conn.execute("""
            SELECT incident_id, attack_pattern, correlation_level
            FROM incident_history
            WHERE case_id = ?
            ORDER BY recorded_at
        """, (case_id,)).fetchall()

        print("Incident history count:", len(history))

        for record in history:
            print("Incident history:", record)

        with sqlite3.connect(
            f"file:{alert_db.as_posix()}?mode=ro",
            uri=True
        ) as alert_conn:
            alert_history = alert_conn.execute("""
                SELECT incident_id, alert_type, correlation_level
                FROM case_alert_history
                WHERE case_id = ?
                ORDER BY created_at
            """, (case_id,)).fetchall()

            print("Alert history count:", len(alert_history))

            for record in alert_history:
                print("Alert history:", record)

print("\nPASS: Recovered history inspected")
print("No database changes made")
