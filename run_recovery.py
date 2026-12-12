"""
Recover persisted incidents without rerunning ML models.

Usage:
    python run_recovery.py --user-id USER_ID
    python run_recovery.py --all-users
"""

import argparse
import json
from contextlib import closing

from src.correlation.event_pipeline import recover_persisted_incidents
from src.correlation.unified_event_store import connect


def summarize(result):
    return {
        "user_id": result["user_id"],
        "stored_event_count": result["stored_event_count"],
        "incident_count": len(result["correlated_incidents"]),
        "case_results": result["case_results"],
        "alert_results": result["alert_results"],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Recover cases and alerts from stored events"
    )

    group = parser.add_mutually_exclusive_group(required=True)

    group.add_argument(
        "--user-id",
        help="Recover incidents for one user",
    )

    group.add_argument(
        "--all-users",
        action="store_true",
        help="Recover incidents for all users with stored events",
    )

    args = parser.parse_args()

    if args.user_id is not None:
        results = [summarize(
            recover_persisted_incidents(args.user_id)
        )]
    else:
        with closing(connect()) as conn:
            rows = conn.execute("""
                SELECT DISTINCT user_id
                FROM security_events
                ORDER BY user_id
            """).fetchall()

        results = []

        for row in rows:
            results.append(
                summarize(
                    recover_persisted_incidents(row["user_id"])
                )
            )

    print(json.dumps({
        "users_processed": len(results),
        "total_incidents": sum(
            item["incident_count"] for item in results
        ),
        "results": results,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
