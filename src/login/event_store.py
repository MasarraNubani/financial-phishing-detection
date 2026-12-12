from pathlib import Path
from datetime import datetime, timezone
import sqlite3

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "runtime" / "login_events.db"


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS login_events (
                event_id TEXT PRIMARY KEY,
                user TEXT NOT NULL,
                pc TEXT NOT NULL,
                activity TEXT NOT NULL,
                event_time TEXT NOT NULL,
                event_time_utc TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_login_user_time
            ON login_events(user, event_time_utc)
        """)


def normalize_time(event_time):
    timestamp = pd.Timestamp(event_time)

    if pd.isna(timestamp) or timestamp.tzinfo is None:
        raise ValueError(
            "Event time must be valid and include a timezone offset."
        )

    return timestamp


def save_event(event_id, user, pc, activity, event_time):
    if not all([event_id, user, pc]):
        raise ValueError("event_id, user and pc are required")

    if activity not in ("Logon", "Logoff"):
        raise ValueError("activity must be Logon or Logoff")

    timestamp = normalize_time(event_time)
    utc_time = timestamp.tz_convert("UTC").isoformat()

    initialize_database()

    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO login_events
            (event_id, user, pc, activity, event_time, event_time_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(event_id),
                str(user),
                str(pc),
                activity,
                timestamp.isoformat(),
                utc_time,
            ),
        )

        return cursor.rowcount == 1


def get_history(user, before_time):
    timestamp = normalize_time(before_time)
    utc_time = timestamp.tz_convert("UTC").isoformat()

    initialize_database()

    with connect() as conn:
        rows = conn.execute(
            """
            SELECT user, pc, activity, event_time AS datetime
            FROM login_events
            WHERE user = ?
              AND event_time_utc < ?
            ORDER BY event_time_utc ASC
            """,
            (user, utc_time),
        ).fetchall()

    return [dict(row) for row in rows]


def count_events():
    initialize_database()

    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM login_events"
        ).fetchone()[0]



def event_exists(event_id):
    initialize_database()

    with connect() as conn:
        row = conn.execute(
            """
            SELECT 1
            FROM login_events
            WHERE event_id = ?
            LIMIT 1
            """,
            (str(event_id),),
        ).fetchone()

    return row is not None
