
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path("data/security_alerts.db")


def register_alert(incident_id, user_id, attack_pattern, level):
    """Register an incident once and return its registration status."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS alert_registry (
                incident_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                attack_pattern TEXT NOT NULL,
                correlation_level TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        cursor = connection.execute("""
            INSERT OR IGNORE INTO alert_registry (
                incident_id,
                user_id,
                attack_pattern,
                correlation_level,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            incident_id,
            user_id,
            attack_pattern,
            level,
            datetime.now(timezone.utc).isoformat()
        ))

        return (
            "NEW"
            if cursor.rowcount == 1
            else "ALREADY_RECORDED"
        )
