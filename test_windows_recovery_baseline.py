from contextlib import closing
from src.correlation.unified_event_store import connect

user_id = "DESKTOP-7UJ59TD\\pc"

with closing(connect()) as conn:
    rows = conn.execute(
        """
        SELECT event_type, COUNT(*) AS total
        FROM security_events
        WHERE user_id = ?
        GROUP BY event_type
        ORDER BY event_type
        """,
        (user_id,),
    ).fetchall()

print("=== WINDOWS RECOVERY BASELINE ===")
print("User:", user_id)

total = 0

for row in rows:
    print(row["event_type"], ":", row["total"])
    total += row["total"]

print("Total stored events:", total)
print("PASS: Read-only baseline completed")
