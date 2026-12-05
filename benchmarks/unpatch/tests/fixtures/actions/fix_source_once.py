# Root fix on the first report; nothing to do afterwards.
from pathlib import Path

p = Path("app.py")
if "label()" in PROMPT:
    p.write_text(p.read_text().replace("    return CATALOG.get(key)", '    return CATALOG.get(key, Item("unknown", 0))'))
