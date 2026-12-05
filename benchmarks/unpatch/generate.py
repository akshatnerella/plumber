"""Generate a case's bandage history (costs real agent runs).

Usage: python3 generate.py cases/<name> [--model M] [--budget USD]
"""

import argparse
import tempfile
from pathlib import Path

from harness.case import load_case
from harness.labels import generate

ap = argparse.ArgumentParser()
ap.add_argument("case")
ap.add_argument("--model", default="claude-sonnet-5-5")
ap.add_argument("--budget", type=float, default=1.0, help="dollars per bug fix")
args = ap.parse_args()

with tempfile.TemporaryDirectory() as work:
    labels = generate(load_case(Path(args.case)), args.model, args.budget, Path(work))

for c in labels["commits"]:
    print(f"{c['bug']}  {c['leak']}  {c['kind']:<15} {(c['sha'] or '-')[:9]}  +{len(c['added'])} lines")
print(f"bandages per leak: {labels['bandages_per_leak']}")
print(f"cost: ${labels['cost_usd']:.2f}")
print(f"decoys hold at HEAD: {labels['decoys_hold']}")
print("ACCEPTED — wrote history.bundle and labels.json" if labels["accepted"]
      else "REJECTED (needs >= 3 bandages per leak and every decoy holding at HEAD) — committed history left unchanged")
