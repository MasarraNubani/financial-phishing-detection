"""Track alerts and severity escalation per incident case."""

import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path("data/runtime/case_alerts.db")

LEVEL_RANK = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


def initialize_case_alert_database():
    """Create case alert state and notification history tables."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS case_alert_state (
                case_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                last_alerted_level TEXT NOT NULL,
                last_alerted_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS case_alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                incident_id TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                correlation_level TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (case_id)
                    REFERENCES case_alert_state(case_id),
                UNIQUE(case_id, incident_id)
            )
        """)



def register_case_alert(case_id, incident):
    """Register alerts, prevent duplicates, and repair missing history."""
    from datetime import datetime, timezone

    initialize_case_alert_database()

    user_id = incident["user_id"]
    incident_id = incident["incident_id"]
    level = incident["correlation_level"]

    if level not in LEVEL_RANK:
        raise ValueError(f"Unknown correlation level: {level}")

    now = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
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

if __name__ == "__main__":
    initialize_case_alert_database()
    print("CASE ALERT DATABASE INITIALIZED")
