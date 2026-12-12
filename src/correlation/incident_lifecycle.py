"""Manage persistent incident cases and their evolution."""

import json
import sqlite3
from contextlib import closing
import uuid
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("data/runtime/incident_lifecycle.db")


def initialize_lifecycle_database():
    """Create tables for cases and their update history."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS incident_cases (
                case_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                current_incident_id TEXT NOT NULL,
                current_pattern TEXT NOT NULL,
                current_level TEXT NOT NULL,
                event_ids TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS incident_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                incident_id TEXT NOT NULL,
                attack_pattern TEXT NOT NULL,
                correlation_level TEXT NOT NULL,
                event_count INTEGER NOT NULL,
                recorded_at TEXT NOT NULL,
                FOREIGN KEY (case_id)
                    REFERENCES incident_cases(case_id),
                UNIQUE(case_id, incident_id)
            )
        """)



def register_or_update_case(incident):
    """Create or update a case using shared event IDs."""
    initialize_lifecycle_database()

    user_id = incident["user_id"]
    incident_id = incident["incident_id"]
    incoming_event_ids = {
        str(event["event_id"])
        for event in incident["events"]
    }

    if not incoming_event_ids:
        raise ValueError("Incident must contain event references")

    now = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")

        existing_cases = connection.execute("""
            SELECT case_id, event_ids
            FROM incident_cases
            WHERE user_id = ?
        """, (user_id,)).fetchall()

        matching_cases = [
            case_id
            for case_id, stored_ids in existing_cases
            if incoming_event_ids.intersection(
                set(json.loads(stored_ids))
            )
        ]

        if len(matching_cases) > 1:
            raise ValueError(
                "Incident overlaps multiple cases; manual merge required"
            )

        if matching_cases:
            case_id = matching_cases[0]

            already_recorded = connection.execute("""
                SELECT 1
                FROM incident_history
                WHERE case_id = ? AND incident_id = ?
            """, (case_id, incident_id)).fetchone()

            if already_recorded:
                return {
                    "case_id": case_id,
                    "status": "ALREADY_RECORDED"
                }

            previous = connection.execute("""
                SELECT event_ids, start_time, end_time,
                       current_level, current_pattern,
                       current_incident_id
                FROM incident_cases
                WHERE case_id = ?
            """, (case_id,)).fetchone()

            level_rank = {
                "LOW": 1,
                "MEDIUM": 2,
                "HIGH": 3,
                "CRITICAL": 4,
            }

            old_level = previous[3]
            new_level = incident["correlation_level"]

            if old_level not in level_rank or new_level not in level_rank:
                raise ValueError("Unknown correlation level")

            if level_rank[new_level] < level_rank[old_level]:
                effective_level = old_level
                effective_pattern = previous[4]
                effective_incident_id = previous[5]
            else:
                effective_level = new_level
                effective_pattern = incident["attack_pattern"]
                effective_incident_id = incident_id

            all_event_ids = sorted(
                set(json.loads(previous[0])) | incoming_event_ids
            )

            start_time = min(
                previous[1], incident["start_time"]
            )
            end_time = max(
                previous[2], incident["end_time"]
            )

            connection.execute("""
                UPDATE incident_cases
                SET current_incident_id = ?,
                    current_pattern = ?,
                    current_level = ?,
                    event_ids = ?,
                    start_time = ?,
                    end_time = ?,
                    updated_at = ?
                WHERE case_id = ?
            """, (
                effective_incident_id,
                effective_pattern,
                effective_level,
                json.dumps(all_event_ids),
                start_time,
                end_time,
                now,
                case_id
            ))

            status = "UPDATED"

        else:
            case_id = str(uuid.uuid4())

            connection.execute("""
                INSERT INTO incident_cases (
                    case_id, user_id, current_incident_id,
                    current_pattern, current_level, event_ids,
                    start_time, end_time, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                case_id,
                user_id,
                incident_id,
                incident["attack_pattern"],
                incident["correlation_level"],
                json.dumps(sorted(incoming_event_ids)),
                incident["start_time"],
                incident["end_time"],
                now
            ))

            status = "CREATED"

        connection.execute("""
            INSERT INTO incident_history (
                case_id, incident_id, attack_pattern,
                correlation_level, event_count, recorded_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            case_id,
            incident_id,
            incident["attack_pattern"],
            incident["correlation_level"],
            incident["event_count"],
            now
        ))

    return {
        "case_id": case_id,
        "status": status
    }

if __name__ == "__main__":
    initialize_lifecycle_database()
    print("INCIDENT LIFECYCLE DATABASE INITIALIZED")
