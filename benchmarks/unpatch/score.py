"""Score every raw run and write results/<date>.md and .json.

Usage: python3 score.py [--raw results/raw] [--cases cases] [--out results]
"""

import argparse
import json
from datetime import date
from pathlib import Path

from harness.scoring import render_markdown, score_all

HERE = Path(__file__).parent
ap = argparse.ArgumentParser()
ap.add_argument("--raw", default=str(HERE / "results" / "raw"))
ap.add_argument("--cases", default=str(HERE / "cases"))
ap.add_argument("--out", default=str(HERE / "results"))
args = ap.parse_args()

by_case, models, skipped = score_all(Path(args.raw), Path(args.cases))
for path in skipped:
    print(f"skipped (made against an older history): {path}")
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
stem = out / date.today().isoformat()
stem.with_suffix(".json").write_text(json.dumps(by_case, indent=1) + "\n")
stem.with_suffix(".md").write_text(render_markdown(by_case, ", ".join(sorted(models))))
print(stem.with_suffix(".md"))
