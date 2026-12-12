import sqlite3
import tempfile
from pathlib import Path

sources = {
    "unified_events": Path("data/runtime/unified_events.db"),
    "incident_lifecycle": Path("data/runtime/incident_lifecycle.db"),
    "case_alerts": Path("data/runtime/case_alerts.db"),
}

test_dir = Path(tempfile.mkdtemp(prefix="financial_recovery_test_"))

print("=== RECOVERY TEST DATABASE BACKUP ===")
print("Test directory:", test_dir)

for name, source in sources.items():
    if not source.is_file():
        raise FileNotFoundError(f"Missing source database: {source}")

    destination = test_dir / f"{name}.db"

    source_uri = f"file:{source.resolve().as_posix()}?mode=ro"

    with sqlite3.connect(source_uri, uri=True) as original:
        with sqlite3.connect(destination) as backup:
            original.backup(backup)

    with sqlite3.connect(destination) as check:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]

    assert result == "ok", f"Backup integrity failed: {name}"

    print(f"PASS: {name}.db copied and verified")

(test_dir / "test_directory.txt").write_text(
    str(test_dir),
    encoding="utf-8",
)

Path("recovery_test_path.txt").write_text(
    str(test_dir),
    encoding="utf-8",
)

print("PASS: All three test databases ready")
print("Original databases unchanged")
print("Recovery not executed")
