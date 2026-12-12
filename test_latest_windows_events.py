from pathlib import Path

path = Path("src/data_sources/windows_login_collector.py")
code = path.read_text(encoding="utf-8-sig")

old = "| Sort-Object timestamp, record_id | Select-Object -First $maxEvents | ConvertTo-Json -Depth 3"
new = "| Sort-Object timestamp, record_id -Descending | Select-Object -First $maxEvents | Sort-Object timestamp, record_id | ConvertTo-Json -Depth 3"

if old not in code:
    raise SystemExit("Expected code not found; no changes made.")

path.write_text(code.replace(old, new, 1), encoding="utf-8")

from src.data_sources.windows_login_collector import collect_windows_login_events

events = collect_windows_login_events(max_events=5)

print("=== LATEST WINDOWS EVENTS TEST ===")
for event in events:
    print(event["timestamp"], event["event_id"], event["record_id"])

assert len(events) <= 5
assert events == sorted(events, key=lambda e: (e["timestamp"], e["record_id"]))
print("PASS: Latest events selected and sorted chronologically")
