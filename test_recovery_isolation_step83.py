from pathlib import Path

import src.correlation.unified_event_store as store
import src.correlation.incident_lifecycle as lifecycle
import src.correlation.case_alert_manager as alerts

test_dir = Path(
    Path("recovery_test_path.txt").read_text(
        encoding="utf-8"
    ).strip()
).resolve()

assert test_dir.is_dir(), "Test directory not found"

modules = {
    "Unified Events": (store, "unified_events.db"),
    "Incident Cases": (lifecycle, "incident_lifecycle.db"),
    "Case Alerts": (alerts, "case_alerts.db"),
}

print("=== RECOVERY DATABASE ISOLATION TEST ===")

for name, (module, filename) in modules.items():
    original = Path(module.DB_PATH).resolve()
    temporary = (test_dir / filename).resolve()

    assert temporary.is_file(), f"Missing test database: {filename}"
    assert original != temporary, "Test path matches production path"
    assert temporary.parent == test_dir, "Unexpected test directory"

    module.DB_PATH = temporary

    assert Path(module.DB_PATH).resolve() == temporary

    print(f"\n{name}")
    print("Original:", original)
    print("Test:", module.DB_PATH)
    print("PASS: Isolated path configured")

print("\nPASS: All three database paths isolated")
print("Recovery not executed")
print("No database changes made")
