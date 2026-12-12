from contextlib import closing
from src.correlation.unified_event_store import connect

with closing(connect()) as conn:
    rows = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """).fetchall()

print("=== DATABASE TABLES ===")

for row in rows:
    print(row["name"])

print("PASS: Database structure inspected")
print("No database changes made")
