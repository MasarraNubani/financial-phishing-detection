import sqlite3
from pathlib import Path

databases = {
    "Cases": (
        Path("data/runtime/incident_lifecycle.db"),
        ["incident_cases", "incident_history"],
    ),
    "Alerts": (
        Path("data/runtime/case_alerts.db"),
        ["case_alert_state", "case_alert_history"],
    ),
}

print("=== RECOVERY BASELINE ===")

for label, (path, tables) in databases.items():
    print(f"\n{label} database: {path}")

    if not path.exists():
        print("WARNING: Database does not exist")
        continue

    with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as conn:
        for table in tables:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()

            if not exists:
                print(f"{table}: TABLE NOT FOUND")
                continue

            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

print("\nPASS: Read-only baseline completed")
print("No database changes made")
