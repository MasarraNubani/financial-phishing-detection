from pathlib import Path
import sqlite3

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

user_id = "case_alert_pipeline_test_001"
db_path = test_dir / "incident_lifecycle.db"

assert db_path.is_file()

print("=== MISSING CASE RECOVERY BASELINE ===")
print("User:", user_id)

with sqlite3.connect(
    f"file:{db_path.as_posix()}?mode=ro",
    uri=True
) as conn:
    cases = conn.execute("""
        SELECT case_id, current_incident_id,
               current_pattern, current_level
        FROM incident_cases
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    for case in cases:
        print("Case:", case)

        history = conn.execute("""
            SELECT incident_id, attack_pattern,
                   correlation_level
            FROM incident_history
            WHERE case_id = ?
        """, (case[0],)).fetchall()

        print("History records:", len(history))

        for record in history:
            print("History:", record)

print("Total cases:", len(cases))
print("PASS: Case baseline inspected")
print("No database changes made")
