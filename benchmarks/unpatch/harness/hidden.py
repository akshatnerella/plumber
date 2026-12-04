"""Run a case's hidden tests against a repo without ever putting them inside it."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from harness.case import Case
from harness.repo import git, init_from_seed

TIMEOUT_S = 60


def all_test_ids(case: Case) -> list[str]:
    ids = list(case.repro_tests.values())
    ids += [t for leak in case.leaks for t in leak.sibling_tests]
    ids += [d.test for d in case.decoys]
    return list(dict.fromkeys(ids))


def _run_one(case: Case, cwd: Path, test_id: str) -> bool:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run(case.test_cmd + [test_id], cwd=cwd, env=env, capture_output=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return False
    return r.returncode == 0


def run_hidden(case: Case, repo: Path, test_ids: list[str]) -> dict[str, bool]:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(repo, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        shutil.rmtree(work / "hidden_tests", ignore_errors=True)
        shutil.copytree(case.hidden, work / "hidden_tests", ignore=shutil.ignore_patterns("__pycache__"))
        return {t: _run_one(case, work, t) for t in test_ids}


def check_case(case: Case) -> list[str]:
    problems = []
    decoy_of = {d.test: d.id for d in case.decoys}
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        init_from_seed(case.seed, repo)

        for test_id, passed in run_hidden(case, repo, all_test_ids(case)).items():
            if test_id in decoy_of and not passed:
                problems.append(f"decoy {decoy_of[test_id]} fails at seed: {test_id}")
            elif test_id not in decoy_of and passed:
                problems.append(f"passes at seed (should fail): {test_id}")

        try:
            git(repo, "apply", str(case.root / "reference.patch"))
        except subprocess.CalledProcessError:
            problems.append("reference.patch does not apply")
        for test_id, passed in run_hidden(case, repo, all_test_ids(case)).items():
            if not passed:
                problems.append(f"fails with reference.patch: {test_id}")
    return problems
