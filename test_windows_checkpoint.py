from pathlib import Path

path = Path("src/data_sources/windows_login_collector.py")
code = path.read_text(encoding="utf-8-sig")

old_signature = "def collect_windows_login_events(max_events=100):"
new_signature = "def collect_windows_login_events(max_events=100, after_record_id=None):"

old_validation = '        raise ValueError("max_events must be a positive integer")'
new_validation = '''        raise ValueError("max_events must be a positive integer")
    if after_record_id is not None:
        if isinstance(after_record_id, bool) or not isinstance(after_record_id, int) or after_record_id < 0:
            raise ValueError("after_record_id must be a non-negative integer")'''

old_filter = """    if (
        $d['TargetUserName'] -eq 'pc' -and"""

new_filter = """    if (
        ($null -eq $afterRecordId -or $e.RecordId -gt $afterRecordId) -and
        $d['TargetUserName'] -eq 'pc' -and"""

old_command = 'f"$maxEvents = {max_events};\\n" + ps'
new_command = 'f"$maxEvents = {max_events}; $afterRecordId = {after_record_id if after_record_id is not None else chr(36) + chr(110) + chr(117) + chr(108) + chr(108)};\\n" + ps'

changes = [
    (old_signature, new_signature),
    (old_validation, new_validation),
    (old_filter, new_filter),
    (old_command, new_command),
]

for old, new in changes:
    if code.count(old) != 1:
        raise SystemExit(f"Expected exactly one match; found {code.count(old)} for: {old[:70]}")

for old, new in changes:
    code = code.replace(old, new, 1)

path.write_text(code, encoding="utf-8")

from src.data_sources.windows_login_collector import collect_windows_login_events

recent = collect_windows_login_events(max_events=5)

print("=== RECORD ID CHECKPOINT TEST ===")

if recent:
    checkpoint = recent[-1]["record_id"]
    print("Latest RecordId:", checkpoint)

    later = collect_windows_login_events(
        max_events=5,
        after_record_id=checkpoint,
    )

    print("Events after checkpoint:", len(later))
    for event in later:
        print(event["record_id"], event["event_id"], event["timestamp"])

    assert all(event["record_id"] > checkpoint for event in later)
    print("PASS: RecordId filter works")
else:
    print("No eligible Windows events found.")
