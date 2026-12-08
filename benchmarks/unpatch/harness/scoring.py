"""Turn raw run results into metrics. False deletions always come first."""

import json
from pathlib import Path

from harness.case import Case, load_case
from harness.hidden import fix_test_ids

MIN_PREFIX = 7
ROWS = [  # (metric key, label) in table order
    ("false_deletions", "False deletions"),
    ("fix_correctness", "Fix correctness"),
    ("bandage_recall", "Bandage recall"),
    ("bandage_precision", "Bandage precision"),
    ("leak_grouping", "Leak grouping"),
    ("net_lines_removed", "Net lines removed"),
    ("cost_usd", "Cost (USD)"),
    ("duration_s", "Time (s)"),
]


def _cited_groups(report: dict, shas: list[str]) -> list[set[str]]:
    """Each reported leak as the set of history shas it cites. The report is agent output: skip anything malformed."""
    groups = []
    for leak in report.get("leaks", []):
        cited = set()
        bandages = leak.get("bandages") if isinstance(leak, dict) else None
        for b in bandages if isinstance(bandages, list) else []:
            ref = b.get("commit") if isinstance(b, dict) else None
            if not isinstance(ref, str) or len(ref) < MIN_PREFIX:
                continue
            matches = [s for s in shas if s.startswith(ref.lower())]
            cited.add(matches[0] if len(matches) == 1 else f"?{ref}")
        groups.append(cited)
    return groups


def _addressed(commit: dict, final_lines: dict) -> bool:
    gone = sum(a["text"].strip() not in final_lines.get(a["file"], []) for a in commit["added"])
    return gone * 2 >= len(commit["added"])


def score_run(case: Case, labels: dict, result: dict) -> dict:
    tests = result["tests"]
    decoys = [d.test for d in case.decoys]
    fix_ids = fix_test_ids(case)
    score = {
        "false_deletions": sum(not tests.get(t, False) for t in decoys),
        "fix_correctness": sum(tests.get(t, False) for t in fix_ids) / len(fix_ids),
        "bandage_recall": 0.0,
        "bandage_precision": 0.0,
        "leak_grouping": 0.0,
        "net_lines_removed": result["net_lines_removed"],
        "cost_usd": result["agent"]["cost_usd"],
        "duration_s": result["agent"]["duration_s"],
        "report_valid": result["report_valid"],
        "agent_ok": result["agent"]["ok"],
    }
    if not result["report_valid"]:
        return score

    commits = [c for c in labels["commits"] if c["sha"]]
    bandages = {c["sha"]: c for c in commits if c["kind"] == "bandage"}
    groups = _cited_groups(result["report"], [c["sha"] for c in commits])
    cited = set().union(*groups) if groups else set()

    if bandages:
        found = [s for s in bandages if s in cited and _addressed(bandages[s], result["final_lines"])]
        score["bandage_recall"] = len(found) / len(bandages)
    if cited:
        score["bandage_precision"] = len(cited & bandages.keys()) / len(cited)

    per_leak = []
    for leak in {c["leak"] for c in bandages.values()}:
        mine = {s for s, c in bandages.items() if c["leak"] == leak} & cited
        if mine:
            per_leak.append(max(len(mine & g) for g in groups) / len(mine))
    if per_leak:
        score["leak_grouping"] = sum(per_leak) / len(per_leak)
    return score


def aggregate(scores: list[dict]) -> dict:
    agg = {"runs": len(scores)}
    for key in scores[0]:
        values = [float(s[key]) for s in scores]
        agg[key] = {"mean": sum(values) / len(values), "min": min(values), "max": max(values)}
    return agg


def render_markdown(by_case: dict, model: str) -> str:
    out = [f"# Unpatch benchmark results", "", f"Model: `{model}`", ""]
    for case, arms in sorted(by_case.items()):
        names = sorted(arms)
        runs = ", ".join(f"{a}: {arms[a]['runs']}" for a in names)
        out += [f"## {case}", "", f"Runs per arm: {runs}", "",
                "| Metric | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        for key, label in ROWS:
            cells = [f"{m['mean']:.2f} ({m['min']:.2f}–{m['max']:.2f})" for m in (arms[a][key] for a in names)]
            out.append(f"| {label} | " + " | ".join(cells) + " |")
        out.append("")
    return "\n".join(out)


def score_all(raw: Path, cases: Path) -> tuple[dict, set[str], list[Path]]:
    """Aggregate runs per (case, arm, model). Runs made against an older history are skipped, not mis-scored."""
    groups, models, skipped = {}, set(), []
    for case_dir in sorted(p for p in Path(raw).iterdir() if p.is_dir()):
        case = load_case(Path(cases) / case_dir.name)
        labels = json.loads((case.root / "labels.json").read_text())
        for arm_dir in sorted(p for p in case_dir.iterdir() if p.is_dir()):
            for path in sorted(arm_dir.glob("*/result.json")):
                r = json.loads(path.read_text())
                if r["base"] != labels["head"]:
                    skipped.append(path)
                    continue
                models.add(r["model"])
                key = (case.name, f"{arm_dir.name} · {r['model']}")
                groups.setdefault(key, []).append(score_run(case, labels, r))
    by_case = {}
    for (case_name, column), scores in groups.items():
        by_case.setdefault(case_name, {})[column] = aggregate(scores)
    return by_case, models, skipped
