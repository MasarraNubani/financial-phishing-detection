import json
from contextlib import closing
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "runtime" / "unified_events.db"


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_timestamp(value):
    timestamp = datetime.fromisoformat(
        str(value).replace("Z", "+00:00")
    )
    if timestamp.tzinfo is None:
        raise ValueError("Event timestamp must include timezone")
    return timestamp.astimezone(timezone.utc)


def initialize_database():
    with closing(connect()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS security_events (
                event_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                event_data TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_security_user_time
            ON security_events(user_id, timestamp_utc)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS source_event_registry (
                source_system TEXT NOT NULL,
                source_event_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PROCESSING'
                    CHECK (status IN ('PROCESSING', 'COMPLETED')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                lease_token TEXT,
                PRIMARY KEY (source_system, source_event_id)
            )
        """)


def save_security_event(event):
    data = event.to_dict() if hasattr(event, "to_dict") else dict(event)
    utc_time = normalize_timestamp(data["timestamp"])

    initialize_database()

    with closing(connect()) as conn, conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO security_events
            (event_id, user_id, event_type, timestamp_utc, event_data)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                data["event_id"],
                data["user_id"],
                data["event_type"],
                utc_time.isoformat(),
                json.dumps(data, ensure_ascii=False),
            ),
        )
        return cursor.rowcount == 1


def get_user_events(user_id, start_time, end_time):
    start = normalize_timestamp(start_time).isoformat()
    end = normalize_timestamp(end_time).isoformat()

    initialize_database()

    with closing(connect()) as conn, conn:
        rows = conn.execute(
            """
            SELECT event_data
            FROM security_events
            WHERE user_id = ?
              AND timestamp_utc BETWEEN ? AND ?
            ORDER BY timestamp_utc ASC
            """,
            (user_id, start, end),
        ).fetchall()

    return [json.loads(row["event_data"]) for row in rows]


def get_source_event_status(source_system, source_event_id):
    """Return the processing status of an original source event."""
    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    with closing(connect()) as conn, conn:
        row = conn.execute("""
            SELECT status
            FROM source_event_registry
            WHERE source_system = ?
              AND source_event_id = ?
        """, (
            source_system.strip(),
            source_event_id.strip(),
        )).fetchone()

    return row["status"] if row else None


def claim_source_event(source_system, source_event_id):
    """
    Atomically claim a new source event.

    Returns a unique lease token when successful.
    Returns None when the source event already exists.
    """
    import uuid

    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    initialize_database()

    lease_token = str(uuid.uuid4())

    with closing(connect()) as conn, conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO source_event_registry
            (source_system, source_event_id, status, lease_token)
            VALUES (?, ?, 'PROCESSING', ?)
        """, (
            source_system.strip(),
            source_event_id.strip(),
            lease_token,
        ))

        if cursor.rowcount == 1:
            return lease_token

        return None


def complete_source_event(source_system, source_event_id, lease_token):
    """
    Complete a source event only if the caller owns
    the current processing lease.

    Returns True when the event is completed.
    Returns False when the token is stale or the
    event is already completed.
    """
    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    if not isinstance(lease_token, str) or not lease_token.strip():
        raise ValueError("lease_token must be a non-empty string")

    with closing(connect()) as conn, conn:
        cursor = conn.execute("""
            UPDATE source_event_registry
            SET status = 'COMPLETED',
                updated_at = CURRENT_TIMESTAMP
            WHERE source_system = ?
              AND source_event_id = ?
              AND lease_token = ?
              AND status = 'PROCESSING'
        """, (
            source_system.strip(),
            source_event_id.strip(),
            lease_token.strip(),
        ))

        return cursor.rowcount == 1


def retry_source_event(source_system, source_event_id, timeout_seconds=300):
    """
    Reclaim an expired PROCESSING event.

    Returns a new lease token when successful.
    Returns None when the event is active, completed, or missing.
    """
    import uuid
    from datetime import datetime, timezone, timedelta

    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")

    source_system = source_system.strip()
    source_event_id = source_event_id.strip()

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=timeout_seconds)
    new_token = str(uuid.uuid4())

    with closing(connect()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT status, updated_at
            FROM source_event_registry
            WHERE source_system = ?
              AND source_event_id = ?
        """, (source_system, source_event_id)).fetchone()

        if row is None or row["status"] != "PROCESSING":
            return None

        updated_at = datetime.fromisoformat(
            row["updated_at"].replace(" ", "T")
        ).replace(tzinfo=timezone.utc)

        if updated_at > cutoff:
            return None

        cursor = conn.execute("""
            UPDATE source_event_registry
            SET lease_token = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE source_system = ?
              AND source_event_id = ?
              AND status = 'PROCESSING'
        """, (new_token, source_system, source_event_id))

        return new_token if cursor.rowcount == 1 else None


def save_security_events_with_lease(
    source_system,
    source_event_id,
    lease_token,
    events,
):
    """
    Atomically save routed events and complete the source claim.

    Returns True on success and False if the lease is no longer valid.
    """
    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    if not isinstance(lease_token, str) or not lease_token.strip():
        raise ValueError("lease_token must be a non-empty string")

    if not isinstance(events, list) or not events:
        raise ValueError("events must be a non-empty list")

    source_system = source_system.strip()
    source_event_id = source_event_id.strip()
    lease_token = lease_token.strip()

    prepared = []

    for event in events:
        data = event.to_dict() if hasattr(event, "to_dict") else dict(event)
        utc_time = normalize_timestamp(data["timestamp"])

        prepared.append((
            data["event_id"],
            data["user_id"],
            data["event_type"],
            utc_time.isoformat(),
            json.dumps(data, ensure_ascii=False),
        ))

    initialize_database()

    with closing(connect()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")

        owner = conn.execute("""
            SELECT 1
            FROM source_event_registry
            WHERE source_system = ?
              AND source_event_id = ?
              AND lease_token = ?
              AND status = 'PROCESSING'
        """, (
            source_system,
            source_event_id,
            lease_token,
        )).fetchone()

        if owner is None:
            return False

        for row in prepared:
            conn.execute("""
                INSERT INTO security_events
                (event_id, user_id, event_type, timestamp_utc, event_data)
                VALUES (?, ?, ?, ?, ?)
            """, row)

        cursor = conn.execute("""
            UPDATE source_event_registry
            SET status = 'COMPLETED',
                updated_at = CURRENT_TIMESTAMP
            WHERE source_system = ?
              AND source_event_id = ?
              AND lease_token = ?
              AND status = 'PROCESSING'
        """, (
            source_system,
            source_event_id,
            lease_token,
        ))

        if cursor.rowcount != 1:
            raise RuntimeError("Failed to complete the source event lease")

    return True
