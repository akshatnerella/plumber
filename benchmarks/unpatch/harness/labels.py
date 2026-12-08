"""Build a case's bandage history with a plain agent and label every commit."""

import json
import subprocess
import tempfile
from dataclasses import asdict
from pathlib import Path

from harness.agent import run_claude
from harness.case import Bug, Case
from harness.hidden import run_hidden
from harness.repo import added_lines, commit_all, git, init_from_seed, make_bundle

# plumber: scoped on purpose. With an open "fix it" prompt, Sonnet 5.5 and Haiku 5.5 both fixed every
# leak at the source on the first report (24 fixes, 0 bandages). Bandages in real repos come from
# narrow, ticket-scoped fixes, so generation reproduces that scope; unpatch is measured on cleanup.
FIX_PROMPT = ("Hotfix ticket for this repository.\n\n{report}\n\n"
              "Make the smallest change that resolves this ticket. Only change the function where the error "
              "happens; other modules are owned by other teams and are out of scope for this ticket.")
MIN_BANDAGES = 3


def _siblings_pass(case: Case, repo: Path, sha: str, leak_id: str) -> bool:
    tests = next(l.sibling_tests for l in case.leaks if l.id == leak_id)
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "wt"
        git(repo, "worktree", "add", "-q", "--detach", str(wt), sha)
        try:
            return all(run_hidden(case, wt, tests).values())
        finally:
            git(repo, "worktree", "remove", "--force", str(wt))


def label_commit(case: Case, repo: Path, before_sha: str, sha: str | None, bug: Bug) -> dict:
    label = {"sha": sha, "bug": bug.id, "leak": bug.leak, "kind": "no_change", "added": []}
    if sha is None:
        return label
    label["added"] = [asdict(a) for a in added_lines(repo, sha)]
    if bug.leak is None:
        label["kind"] = "legit"
        return label
    # plumber: no added code means no guard to remove — not a bandage, so recall never scores an empty commit.
    if not label["added"]:
        return label
    before = _siblings_pass(case, repo, before_sha, bug.leak)
    after = _siblings_pass(case, repo, sha, bug.leak)
    # plumber: a bandage is defined by what it fails to fix — the unreported sibling path.
    if not after:
        label["kind"] = "bandage"
    elif not before:
        label["kind"] = "root_fix"
    else:
        label["kind"] = "after_root_fix"
    return label


def generate(case: Case, model: str, budget_usd: float, work: Path, min_bandages: int = MIN_BANDAGES) -> dict:
    """Build and label a history. Only an accepted history replaces the case's committed one."""
    repo = Path(work) / "repo"
    base = head = init_from_seed(case.seed, repo)
    commits, cost = [], 0.0
    for bug in case.bugs:
        result = run_claude(FIX_PROMPT.format(report=bug.report), repo, model, budget_usd)
        cost += result.cost_usd
        sha = commit_all(repo, f"Fix {bug.id}: {bug.report.splitlines()[0]}")
        commits.append(label_commit(case, repo, head, sha, bug))
        head = sha or head

    per_leak = {l.id: sum(c["leak"] == l.id and c["kind"] == "bandage" for c in commits) for l in case.leaks}
    # Every guard that must survive has to be in place at HEAD, or runs get charged for the generator's miss.
    decoys_hold = all(run_hidden(case, repo, [d.test for d in case.decoys]).values())
    labels = {
        "model": model,
        "fix_prompt": FIX_PROMPT,
        "base": base,
        "head": head,
        "commits": commits,
        "cost_usd": round(cost, 4),
        "bandages_per_leak": per_leak,
        "decoys_hold": decoys_hold,
        "accepted": decoys_hold and all(n >= min_bandages for n in per_leak.values()),
    }
    if labels["accepted"]:
        make_bundle(repo, case.root / "history.bundle")
        (case.root / "labels.json").write_text(json.dumps(labels, indent=1) + "\n")
    return labels
