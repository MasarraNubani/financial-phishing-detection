import subprocess
import json
import os


def windows_login_target():
    """Resolve the configured Windows account and domain."""
    username = os.environ.get("FPD_WINDOWS_USERNAME")
    domain = os.environ.get("FPD_WINDOWS_DOMAIN")
    if username is None and domain is None:
        return ("pc", "DESKTOP-7UJ59TD")

    if not username or not username.strip() or not domain or not domain.strip():
        raise ValueError("Set both FPD_WINDOWS_USERNAME and FPD_WINDOWS_DOMAIN")

    return (username.strip(), domain.strip())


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

    username, domain = windows_login_target()
    ps = r"""
$ErrorActionPreference = 'Stop'

$query = "*[System[(EventID=4624 or EventID=4634 or EventID=4647) and EventRecordID > $checkpoint]]"

try {
    $events = Get-WinEvent -LogName Security -FilterXPath $query
} catch {
    if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound,*') {
        return
    }
    throw
}

$filtered = foreach ($e in $events) {
    [xml]$x = $e.ToXml()
    $d = @{}

    foreach ($v in $x.Event.EventData.Data) {
        $d[$v.Name] = $v.'#text'
    }

    if (
        $d['TargetUserName'] -eq $env:FPD_WINDOWS_USERNAME -and
        $d['TargetDomainName'] -eq $env:FPD_WINDOWS_DOMAIN -and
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
        + ";\n"
    )

    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            prefix + ps,
        ],
        env={
            **os.environ,
            "FPD_WINDOWS_USERNAME": username,
            "FPD_WINDOWS_DOMAIN": domain,
        },
        creationflags=subprocess.CREATE_NO_WINDOW,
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


def build_login_history(events):
    """Convert collected Windows records into chronological activity history."""
    history = []

    for event in events:
        if event["event_id"] not in (4624, 4634):
            continue

        history.append({
            "user": f'{event["domain"]}\\{event["username"]}',
            "pc": event["domain"],
            "activity": "Logon" if event["event_id"] == 4624 else "Logoff",
            "datetime": event["timestamp"],
            "source_event_id": event["record_id"],
            "logon_id": event["logon_id"],
        })

    return sorted(history, key=lambda item: item["datetime"])

