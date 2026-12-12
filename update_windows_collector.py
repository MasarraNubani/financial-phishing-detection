from pathlib import Path
import shutil

path = Path("src/data_sources/windows_login_collector.py")
backup = path.with_suffix(".py.bak")

original = path.read_text(encoding="utf-8-sig")

if "def collect_windows_login_events(" not in original:
    raise SystemExit("Collector function not found. No changes made.")

if "def build_login_history(" not in original:
    raise SystemExit("History function not found. No changes made.")

history_code = original[
    original.index("def build_login_history("):
]

# Keep the history function, without the old demonstration block.
history_code = history_code.split(
    '\n\nif __name__ == "__main__":'
)[0]

new_code = '''import subprocess
import json


def collect_windows_login_events(
    max_events=100,
    after_record_id=None,
    oldest_first=False,
):
    if (
        isinstance(max_events, bool)
        or not isinstance(max_events, int)
        or max_events <= 0
    ):
        raise ValueError("max_events must be a positive integer")

    if not isinstance(oldest_first, bool):
        raise ValueError("oldest_first must be a boolean")

    if after_record_id is not None:
        if (
            isinstance(after_record_id, bool)
            or not isinstance(after_record_id, int)
            or after_record_id < 0
        ):
            raise ValueError(
                "after_record_id must be a non-negative integer"
            )

    checkpoint = (
        after_record_id
        if after_record_id is not None
        else 0
    )

    ps = r"""
$ErrorActionPreference = 'Stop'

$query = "*[System[(EventID=4624 or EventID=4634 or EventID=4647) and EventRecordID > $checkpoint]]"

$events = Get-WinEvent -LogName Security -FilterXPath $query

$filtered = foreach ($e in $events) {
    [xml]$x = $e.ToXml()
    $d = @{}

    foreach ($v in $x.Event.EventData.Data) {
        $d[$v.Name] = $v.'#text'
    }

    if (
        $d['TargetUserName'] -eq 'pc' -and
        $d['TargetDomainName'] -eq 'DESKTOP-7UJ59TD' -and
        (
            $d['LogonType'] -eq '2' -or
            $e.Id -eq 4647
        )
    ) {
        [PSCustomObject]@{
            record_id = [long]$e.RecordId
            event_id = [int]$e.Id
            timestamp = $e.TimeCreated.ToString('o')
            username = $d['TargetUserName']
            domain = $d['TargetDomainName']
            logon_id = $d['TargetLogonId']
            logon_type = $d['LogonType']
        }
    }
}

if ($oldestFirst) {
    $selected = $filtered |
        Sort-Object record_id |
        Select-Object -First $maxEvents
} else {
    $selected = $filtered |
        Sort-Object record_id -Descending |
        Select-Object -First $maxEvents |
        Sort-Object record_id
}

$selected | ConvertTo-Json -Depth 3
"""

    prefix = (
        f"$checkpoint = {checkpoint}; "
        f"$maxEvents = {max_events}; "
        f"$oldestFirst = "
        + ("$true" if oldest_first else "$false")
        + ";\\\\n"
    )

    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            prefix.replace("\\\\\\\\n", "\\n") + ps,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )

    if not result.stdout.strip():
        return []

    data = json.loads(result.stdout)

    return data if isinstance(data, list) else [data]


'''

updated = new_code + history_code + "\n"

compile(updated, str(path), "exec")
shutil.copy2(path, backup)
path.write_text(updated, encoding="utf-8")

print("=== WINDOWS COLLECTOR UPDATE ===")
print("Backup:", backup)
print("Updated:", path)
print("PASS: Collector updated")
print("No database changes made")
