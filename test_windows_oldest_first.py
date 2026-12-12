from pathlib import Path

path = Path("src/data_sources/windows_login_collector.py")
code = path.read_text(encoding="utf-8-sig")

old_signature = "def collect_windows_login_events(max_events=100, after_record_id=None):"
new_signature = "def collect_windows_login_events(max_events=100, after_record_id=None, oldest_first=False):"

old_validation = '    if after_record_id is not None:'
new_validation = '''    if not isinstance(oldest_first, bool):
        raise ValueError("oldest_first must be a boolean")
    if after_record_id is not None:'''

old_pipeline = "| Sort-Object timestamp, record_id -Descending | Select-Object -First $maxEvents | Sort-Object timestamp, record_id | ConvertTo-Json -Depth 3"

new_pipeline = """| Sort-Object timestamp, record_id -Descending | Select-Object -First $maxEvents | Sort-Object timestamp, record_id | ConvertTo-Json -Depth 3"""

old_command = 'f"$maxEvents = {max_events}; $afterRecordId = {after_record_id if after_record_id is not None else chr(36) + chr(110) + chr(117) + chr(108) + chr(108)};\\n" + ps'

new_command = '''f"$maxEvents = {max_events}; $afterRecordId = {after_record_id if after_record_id is not None else '$null'}; $oldestFirst = {'$true' if oldest_first else '$false'};\\n" + ps.replace(
                old_pipeline,
                "| Sort-Object timestamp, record_id | Select-Object -First $maxEvents | ConvertTo-Json -Depth 3"
                if oldest_first else old_pipeline
            )'''

changes = [
    (old_signature, new_signature),
    (old_validation, new_validation),
    (old_command, new_command),
]

for old, new in changes:
    if code.count(old) != 1:
        raise SystemExit(f"Expected one match, found {code.count(old)}: {old[:70]}")

for old, new in changes:
    code = code.replace(old, new, 1)

path.write_text(code, encoding="utf-8")

from src.data_sources.windows_login_collector import collect_windows_login_events

events = collect_windows_login_events(
    max_events=5,
    after_record_id=2467760,
    oldest_first=True,
)

print("=== OLDEST-FIRST CHECKPOINT TEST ===")
print("Collected:", len(events))

for event in events:
    print(event["record_id"], event["event_id"], event["timestamp"])

assert all(event["record_id"] > 2467760 for event in events)
assert events == sorted(events, key=lambda e: (e["timestamp"], e["record_id"]))

print("PASS: Oldest-first checkpoint collection")
