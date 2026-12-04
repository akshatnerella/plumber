"""Run an arm against a case's frozen history (costs real agent runs).

Usage: python3 run.py cases/<name> --arm baseline [--runs 3] [--model M] [--budget USD] [--out DIR]
"""

import argparse
from pathlib import Path

from harness.arms import run_arm
from harness.case import load_case

ap = argparse.ArgumentParser()
ap.add_argument("case")
ap.add_argument("--arm", required=True, choices=["baseline", "unpatch"])
ap.add_argument("--runs", type=int, default=3)
ap.add_argument("--model", default="claude-sonnet-5-5")
ap.add_argument("--budget", type=float, default=5.0, help="dollars per run")
ap.add_argument("--out", default=str(Path(__file__).parent / "results" / "raw"))
args = ap.parse_args()

for d in run_arm(load_case(Path(args.case)), args.arm, args.runs, args.model, args.budget, Path(args.out)):
    print(d)
