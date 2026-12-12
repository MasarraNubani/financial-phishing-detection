from pathlib import Path

path = Path("src/correlation/case_alert_manager.py")
source = path.read_text(encoding="utf-8")

start = source.index("def register_case_alert(")
end = source.index('\nif __name__ == "__main__":', start)

replacement = '''def register_case_alert(case_id, incident):
    """Register alerts, prevent duplicates, and repair missing history."""
    from datetime import datetime, timezone

    initialize_case_alert_database()

    user_id = incident["user_id"]
    incident_id = incident["incident_id"]
    level = incident["correlation_level"]

    if level not in LEVEL_RANK:
        raise ValueError(f"Unknown correlation level: {level}")

    now = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("BEGIN IMMEDIATE")

        recorded = connection.execute("""
            SELECT alert_type
            FROM case_alert_history
            WHERE case_id = ? AND incident_id = ?
        """, (case_id, incident_id)).fetchone()

        if recorded is not None:
            return {
                "case_id": case_id,
                "incident_id": incident_id,
                "status": "ALREADY_RECORDED",
            }

        existing = connection.execute("""
            SELECT last_alerted_level
            FROM case_alert_state
            WHERE case_id = ?
        """, (case_id,)).fetchone()

        if existing is None:
            connection.execute("""
                INSERT INTO case_alert_state (
                    case_id, user_id,
                    last_alerted_level, last_alerted_at
                )
                VALUES (?, ?, ?, ?)
            """, (case_id, user_id, level, now))

            alert_type = "NEW_ALERT"

        elif LEVEL_RANK[level] > LEVEL_RANK[existing[0]]:
            connection.execute("""
                UPDATE case_alert_state
                SET last_alerted_level = ?,
                    last_alerted_at = ?
                WHERE case_id = ?
            """, (level, now, case_id))

            alert_type = "ESCALATED_ALERT"

        else:
            alert_type = "RECOVERED_HISTORY"

        connection.execute("""
            INSERT INTO case_alert_history (
                case_id, incident_id, alert_type,
                correlation_level, created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            case_id, incident_id, alert_type,
            level, now
        ))

    return {
        "case_id": case_id,
        "incident_id": incident_id,
        "status": (
            "HISTORY_REPAIRED"
            if alert_type == "RECOVERED_HISTORY"
            else alert_type
        ),
    }
'''

updated = source[:start] + replacement + source[end:]

compile(updated, str(path), "exec")
path.write_text(updated, encoding="utf-8")

print("PASS: Alert manager updated")
print("PASS: Python syntax validated")
print("PASS: No database changes made")
