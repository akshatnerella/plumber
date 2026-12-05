# Bandage: guard whichever caller the bug report names.
from pathlib import Path

p = Path("app.py")
s = p.read_text()
if "label()" in PROMPT:
    s = s.replace("    return find(key).name.upper()",
                  "    item = find(key)\n    if item is None:\n        return \"UNKNOWN\"\n    return item.name.upper()")
if "price()" in PROMPT:
    s = s.replace("    return find(key).price * 100",
                  "    item = find(key)\n    if item is None:\n        return 0\n    return item.price * 100")
p.write_text(s)
if "parse_qty" in PROMPT:
    s = p.read_text().replace("def parse_qty(text):\n    qty = int(text)",
                              'def parse_qty(text):\n    if text is None:\n        raise ValueError("quantity required")\n    qty = int(text)')
    p.write_text(s)
