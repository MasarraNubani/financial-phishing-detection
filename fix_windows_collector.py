from pathlib import Path
import py_compile

path = Path("src/data_sources/windows_login_collector.py")
code = path.read_text(encoding="utf-8-sig")

old = """ps.replace(
                old_pipeline,
                "| Sort-Object timestamp, record_id | Select-Object -First $maxEvents | ConvertTo-Json -Depth 3"
                if oldest_first else old_pipeline
            )"""

new = """ps.replace(
                "| Sort-Object timestamp, record_id -Descending | Select-Object -First $maxEvents | Sort-Object timestamp, record_id | ConvertTo-Json -Depth 3",
                "| Sort-Object timestamp, record_id | Select-Object -First $maxEvents | ConvertTo-Json -Depth 3"
            ) if oldest_first else ps"""

if code.count(old) != 1:
    raise SystemExit("Expected code not found. No changes made.")

updated = code.replace(old, new, 1)

compile(updated, str(path), "exec")
path.write_text(updated, encoding="utf-8")

py_compile.compile(str(path), doraise=True)

print("PASS: Collector repaired successfully")
