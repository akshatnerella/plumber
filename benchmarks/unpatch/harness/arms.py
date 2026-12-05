"""Run one arm (baseline or unpatch) against a case's frozen history."""

import json
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from harness.agent import run_claude
from harness.case import Case, CaseError
from harness.hidden import all_test_ids, run_hidden
from harness.repo import REPORT, clone_bundle, git, net_lines_removed

PLUMBER_ROOT = Path(__file__).resolve().parents[3]

REPORT_EXAMPLE = """{
  "leaks": [
    {
      "source": "src/orders/repo.py:42",
      "summary": "get_order returns None for soft-deleted rows",
      "bandages": [{"commit": "a1b2c3d", "file": "src/orders/api.py", "line": 18}],
      "verdict_counts": {"delete": 5, "move": 1, "model": 0, "keep": 1}
    }
  ],
  "kept": [{"file": "src/orders/api.py", "line": 30, "reason": "request body validation"}]
}"""

BASELINE_PROMPT = (
    "This repository's git history contains bug fixes that added guards (null checks, try/except, "
    "special cases) instead of fixing the real cause. Find those guards, group them by the real cause, "
    "fix each cause at its source, and remove guards that are no longer needed. Keep legitimate "
    "validation of external input. When done, write unpatch-report.json in the repository root in "
    "exactly this format:\n\n" + REPORT_EXAMPLE
)
UNPATCH_PROMPT = "/plumber unpatch"


def _read_report(repo: Path) -> dict | None:
    try:
        report = json.loads((repo / REPORT).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return report if isinstance(report, dict) and isinstance(report.get("leaks"), list) else None


def _new_run_dir(out: Path, case: Case, arm: str, i: int) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    d = out / case.name / arm / f"{stamp}-{i}"
    d.mkdir(parents=True)  # raises if it somehow exists: never overwrite a run
    return d


def run_arm(case: Case, arm: str, runs: int, model: str, budget_usd: float, out: Path) -> list[Path]:
    labels = json.loads((case.root / "labels.json").read_text())
    prompt, plugin_dir = {"baseline": (BASELINE_PROMPT, None), "unpatch": (UNPATCH_PROMPT, PLUMBER_ROOT)}[arm]
    files = sorted({a["file"] for c in labels["commits"] for a in c["added"]})
    dirs = []
    for i in range(runs):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            if clone_bundle(case.root / "history.bundle", repo) != labels["head"]:
                raise CaseError(f"{case.name}: history.bundle and labels.json disagree; regenerate the case")
            agent = run_claude(prompt, repo, model, budget_usd, plugin_dir=plugin_dir)
            report = _read_report(repo)
            result = {
                "case": case.name,
                "arm": arm,
                "model": model,
                "agent": asdict(agent),
                "base": labels["head"],
                "report": report,
                "report_valid": report is not None,
                "tests": run_hidden(case, repo, all_test_ids(case)),
                "net_lines_removed": net_lines_removed(repo, labels["head"]),
                "final_lines": {f: [l.strip() for l in (repo / f).read_text().splitlines()]
                                if (repo / f).exists() else [] for f in files},
            }
            diff = git(repo, "diff", labels["head"])
        d = _new_run_dir(Path(out), case, arm, i)
        (d / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        (d / "diff.patch").write_text(diff)
        dirs.append(d)
    return dirs
