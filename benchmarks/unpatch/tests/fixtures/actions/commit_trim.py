# Deletes one blank line and commits it, like an agent that commits its own work.
import subprocess
from pathlib import Path

p = Path("app.py")
lines = p.read_text().split("\n")
lines.pop(lines.index(""))
p.write_text("\n".join(lines))
subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@a", "commit", "-qam", "cleanup"], check=True)
