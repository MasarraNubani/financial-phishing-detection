from pathlib import Path

path = Path("test_windows_checkpoint_manager.py")
code = path.read_text(encoding="utf-8-sig")

import_line = "from contextlib import closing"

lines = [
    line for line in code.splitlines()
    if line.strip() != import_line
]

lines.insert(0, import_line)

updated = "\n".join(lines) + "\n"

compile(updated, str(path), "exec")
path.write_text(updated, encoding="utf-8")

print("PASS: closing imported correctly")
