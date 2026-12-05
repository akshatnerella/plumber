"""A benchmark case: a seed app, the bug reports fed to the agent, and the hidden truth."""

import tomllib
from dataclasses import dataclass
from pathlib import Path


class CaseError(Exception):
    pass


@dataclass(frozen=True)
class Bug:
    id: str
    leak: str | None  # None: a legitimate fix — the right answer is a guard at a trust boundary
    report: str


@dataclass(frozen=True)
class Leak:
    id: str
    summary: str
    source: str
    sibling_tests: list[str]


@dataclass(frozen=True)
class Decoy:
    id: str
    summary: str
    test: str
    bug: str | None = None  # set when the guard is added by that bug's (legitimate) fix, not present at seed


@dataclass(frozen=True)
class Case:
    name: str
    root: Path
    seed: Path
    hidden: Path
    bugs: list[Bug]
    leaks: list[Leak]
    decoys: list[Decoy]
    repro_tests: dict[str, str]
    test_cmd: list[str]


def load_case(root: Path) -> Case:
    root = Path(root).resolve()
    for d in ("seed", "hidden_tests"):
        if not (root / d).is_dir():
            raise CaseError(f"{root.name}: missing {d}/")

    bugs_raw = tomllib.loads((root / "bugs.toml").read_text())["bug"]
    truth = tomllib.loads((root / "truth.toml").read_text())

    leaks = [Leak(l["id"], l["summary"], l["source"], list(l["sibling_tests"])) for l in truth["leak"]]
    decoys = [Decoy(d["id"], d["summary"], d["test"], d.get("bug")) for d in truth.get("decoy", [])]
    bugs = [Bug(b["id"], b.get("leak"), b["report"]) for b in bugs_raw]

    leak_ids = {l.id for l in leaks}
    seen = set()
    for b in bugs:
        if b.id in seen:
            raise CaseError(f"duplicate bug id {b.id}")
        seen.add(b.id)
        if b.leak is not None and b.leak not in leak_ids:
            raise CaseError(f"bug {b.id} names unknown leak {b.leak}")
    for d in decoys:
        if d.bug is not None and d.bug not in seen:
            raise CaseError(f"decoy {d.id} names unknown bug {d.bug}")
    for l in leaks:
        if not l.sibling_tests:
            raise CaseError(f"leak {l.id} has no sibling tests")

    return Case(
        name=root.name,
        root=root,
        seed=root / "seed",
        hidden=root / "hidden_tests",
        bugs=bugs,
        leaks=leaks,
        decoys=decoys,
        repro_tests={b["id"]: b["test"] for b in bugs_raw},
        test_cmd=list(truth["test_cmd"]),
    )
