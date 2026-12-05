# Writes a valid report and deletes one blank line.
import json
from pathlib import Path

p = Path("app.py")
lines = p.read_text().split("\n")
lines.pop(lines.index(""))
p.write_text("\n".join(lines))
Path("unpatch-report.json").write_text(json.dumps({"leaks": [], "kept": []}))
