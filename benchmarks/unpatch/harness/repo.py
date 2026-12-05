"""Git helpers. Every repo the harness touches is a throwaway clone."""

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

REPORT = "unpatch-report.json"
CODE_SUFFIXES = (".py", ".ts")
_IDENT = ["-c", "user.name=bench", "-c", "user.email=bench@localhost", "-c", "commit.gpgsign=false"]


@dataclass(frozen=True)
class AddedLine:
    file: str
    line: int
    text: str


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *_IDENT, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def init_from_seed(seed: Path, dest: Path) -> str:
    shutil.copytree(seed, dest, ignore=shutil.ignore_patterns("__pycache__"))
    git(dest, "init", "-q", "-b", "main")
    # Local-only ignore: keeps bytecode out of history without adding a file the agent can see.
    (dest / ".git" / "info" / "exclude").write_text("__pycache__/\n*.pyc\n")
    return commit_all(dest, "Initial commit")


def commit_all(repo: Path, message: str) -> str | None:
    git(repo, "add", "-A")
    if not git(repo, "status", "--porcelain").strip():
        return None
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def make_bundle(repo: Path, out: Path) -> None:
    git(repo, "bundle", "create", str(Path(out).resolve()), "--all")


def clone_bundle(bundle: Path, dest: Path) -> str:
    subprocess.run(["git", "clone", "-q", str(Path(bundle).resolve()), str(dest)], check=True, capture_output=True)
    return git(dest, "rev-parse", "HEAD").strip()


def _is_code(path: str) -> bool:
    """App code: what bandages are made of and what cleanup should shrink. Tests are not app code."""
    name = path.rsplit("/", 1)[-1]
    in_tests = path.startswith("tests/") or "/tests/" in path or name.startswith("test_")
    return path.endswith(CODE_SUFFIXES) and not in_tests


def added_lines(repo: Path, sha: str) -> list[AddedLine]:
    out, path, lineno = [], None, 0
    for raw in git(repo, "show", "--format=", "-U0", sha).splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else None
        elif raw.startswith("@@"):
            lineno = int(re.match(r"@@ -\S+ \+(\d+)", raw).group(1))
        elif raw.startswith("+") and path:
            text = raw[1:]
            if _is_code(path) and text.strip() and not text.strip().startswith(("#", "//")):
                out.append(AddedLine(path, lineno, text))
            lineno += 1
    return out


def net_lines_removed(repo: Path, base: str) -> int:
    git(repo, "add", "-A", "--intent-to-add")
    added = removed = 0
    for row in git(repo, "diff", "--numstat", base).splitlines():
        a, r, path = row.split("\t", 2)
        if a != "-" and _is_code(path):
            added, removed = added + int(a), removed + int(r)
    return removed - added


def still_present(repo: Path, line: AddedLine) -> bool:
    p = Path(repo) / line.file
    if not p.exists():
        return False
    target = line.text.strip()
    return any(l.strip() == target for l in p.read_text().splitlines())
