from pathlib import Path

path = Path("test_windows_checkpoint_manager.py")
code = path.read_text(encoding="utf-8-sig")

old = "with sqlite3.connect(test_db) as conn:"
new = "with sqlite3.connect(test_db) as conn:"

if code.count(old) != 1:
    raise SystemExit("Expected test database connection not found exactly once.")

code = code.replace(
    "import sqlite3\n",
    "import sqlite3\nfrom contextlib import closing\n",
    1
)

code = code.replace(
    old,
    "with closing(sqlite3.connect(test_db)) as conn, conn:",
    1
)

compile(code, str(path), "exec")
path.write_text(code, encoding="utf-8")

print("PASS: Test database connection fixed")
