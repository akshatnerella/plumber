"""Validate a case: bugs reproduce at seed, decoys hold, reference.patch solves it.

Usage: python3 check.py cases/<name>
"""

import sys
from pathlib import Path

from harness.case import load_case
from harness.hidden import check_case

problems = check_case(load_case(Path(sys.argv[1])))
print("\n".join(problems) or "OK")
sys.exit(1 if problems else 0)
