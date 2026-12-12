from pathlib import Path

path = Path("src/data_sources/windows_checkpoint.py")
code = path.read_text(encoding="utf-8-sig")

old_import = "import sqlite3"
new_import = "import sqlite3\nfrom contextlib import closing"

old_connection = "with sqlite3.connect(db_path) as conn:"
new_connection = "with closing(sqlite3.connect(db_path)) as conn, conn:"

if code.count(old_import) != 1:
    raise SystemExit("SQLite import not found exactly once. No changes made.")

if code.count(old_connection) != 2:
    raise SystemExit("Expected two database connections. No changes made.")

code = code.replace(old_import, new_import, 1)
code = code.replace(old_connection, new_connection)

compile(code, str(path), "exec")
path.write_text(code, encoding="utf-8")

print("PASS: SQLite connections now close explicitly")
