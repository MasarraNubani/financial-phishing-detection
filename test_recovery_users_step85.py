from pathlib import Path
import sqlite3

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

db_path = test_dir / "unified_events.db"

assert db_path.is_file(), "Test database not found"

print("=== RECOVERY TEST USERS ===")

with sqlite3.connect(
    f"file:{db_path.as_posix()}?mode=ro",
    uri=True,
) as conn:
    rows = conn.execute("""
        SELECT user_id, COUNT(*) AS total
        FROM security_events
        GROUP BY user_id
        ORDER BY total DESC
    """).fetchall()

for user_id, total in rows:
    print(f"User: {user_id} | Stored events: {total}")

print("PASS: Test users inspected")
print("No database changes made")
