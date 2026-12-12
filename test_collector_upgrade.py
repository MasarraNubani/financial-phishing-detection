from pathlib import Path

path = Path("src/data_sources/windows_login_collector.py")
code = path.read_text(encoding="utf-8-sig")

old = "def collect_windows_login_events(max_events=100):"
new = """def collect_windows_login_events(max_events=100):
    if not isinstance(max_events, int) or isinstance(max_events, bool) or max_events <= 0:
        raise ValueError("max_events must be a positive integer")
"""

if old not in code:
    raise SystemExit("Function signature not found; no changes made.")

old_limit = "| Select-Object -First 100 | ConvertTo-Json -Depth 3"
new_limit = "| Sort-Object timestamp, record_id | Select-Object -First $maxEvents | ConvertTo-Json -Depth 3"

if old_limit not in code:
    raise SystemExit("Event limit not found; no changes made.")

code = code.replace(old, new, 1)
code = code.replace(old_limit, new_limit, 1)

old_command = '["powershell.exe", "-NoProfile", "-Command", ps]'
new_command = '["powershell.exe", "-NoProfile", "-Command", f"$maxEvents = {max_events};\\n" + ps]'

if old_command not in code:
    raise SystemExit("PowerShell invocation not found; no changes made.")

code = code.replace(old_command, new_command, 1)

path.write_text(code, encoding="utf-8")

from src.data_sources.windows_login_collector import collect_windows_login_events

events = collect_windows_login_events(max_events=5)

print("=== COLLECTOR TEST ===")
print("Collected:", len(events))
for event in events:
    print(event["timestamp"], event["event_id"], event["record_id"])

assert len(events) <= 5
assert events == sorted(events, key=lambda e: (e["timestamp"], e["record_id"]))
print("PASS: Limit and chronological order")
