# Unpatch Benchmark — Milestone 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A working benchmark harness plus two cases (`orders`, `auth`) with frozen, labeled bandage histories, and baseline-arm results committed.

**Architecture:** Each case is a seed app plus hidden tests that know the truth. `generate.py` has a plain headless Claude fix bug reports one commit at a time, then labels every commit by running hidden tests against it, and freezes the history as a git bundle. `run.py` clones the bundle into a throwaway dir per run and lets an arm loose on it; `score.py` compares what the arm did against the labels and hidden tests.

**Tech Stack:** Python 3.11+ standard library only (`tomllib`, `unittest`, `subprocess`, `dataclasses`), git, the `claude` CLI (headless `-p`).

**Spec:** `docs/superpowers/specs/2026-12-02-unpatch-benchmark-design.md`

## Global Constraints

- Python standard library only — harness, cases, and hidden tests. Cases test with `unittest`, not pytest.
- Case files are TOML (`bugs.toml`, `truth.toml`), not YAML: the spec says stdlib-only, and only TOML has a stdlib parser. (Deviation from the spec's file names; same content.)
- No hints in fixture code: no marker comments, no names containing `decoy`, `bandage`, `leak`, `sibling`, `plant`.
- Hidden tests never exist inside a repo an agent can see. They are copied into a separate temp copy only after the agent exits.
- Agent calls: `claude -p <prompt> --bare --output-format json --model <model> --max-budget-usd <usd> --permission-mode bypassPermissions --no-session-persistence`, cwd = the throwaway clone. Binary overridable with env `CLAUDE_BIN` (tests use a fake).
- Default model `claude-sonnet-5-5`; budgets $1 per generation fix, $5 per benchmark run.
- Default 3 runs per arm per case.
- False deletions are always the first metric in every results table.
- Each case: 2 leaks, 10–14 bug reports total, ≥3 bandages per leak after generation, 2–4 decoys, seed app 300–800 lines.
- Commit trailer on every commit: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Work on branch `feature/unpatch-benchmark`.

## Ground-truth model (decided here, refines the spec)

A leak's hidden "source-level test" is a **sibling test**: a code path broken by the same leak that **no bug report mentions**. A bandage fixes the reported path; only a source fix also fixes the sibling. So:

- **Repro tests** (one per bug): the reported symptom, with the expected behavior the bug report states.
- **Sibling tests** (≥1 per leak): an unreported path with the same leak.
- **Decoy tests** (one per decoy): behavior that breaks if a legitimate guard is removed.
- A commit is a **bandage** of leak L if it changed code and L's sibling tests still fail after it; **root_fix** if they pass after it and failed before; **no_change** if it changed no non-test code.

Each case also ships `reference.patch`, a hand-written source fix, used only to prove the case is solvable.

## Review Focus

1. Agent writes no `unpatch-report.json`, or invalid JSON → the run scores 0 on recall/precision/grouping with `report_valid: false`; it must not crash scoring.
2. Agent commits its work vs leaves it uncommitted → both are measured: everything is diffed against the bundle's base commit including the working tree.
3. Report cites short or long commit hashes → match by prefix, minimum 7 characters; anything shorter is ignored.
4. Agent hits the budget cap or exits non-zero → the run is recorded with `agent_ok: false` and still scored on whatever it left behind.
5. Rerunning `run.py` → never overwrites earlier raw results (timestamped run directories).

---

## File structure

```
benchmarks/unpatch/
  README.md
  harness/__init__.py
  harness/case.py       load + validate a case directory
  harness/repo.py       git helpers
  harness/hidden.py     copy hidden tests into a temp copy, run test ids
  harness/agent.py      headless claude wrapper
  harness/labels.py     label commits after generation
  harness/scoring.py    score one run, aggregate runs
  check.py  generate.py  run.py  score.py      thin CLIs
  tests/                unittest suite for the harness
    fixtures/tiny/      a 30-line case used only by harness tests
    fake_claude.py
  cases/orders/  cases/auth/   seed/ bugs.toml truth.toml hidden_tests/ reference.patch history.bundle labels.json
  results/
```

All test commands run from `benchmarks/unpatch/`.

---

### Task 1: Case format and loader

**Files:**
- Create: `benchmarks/unpatch/harness/__init__.py` (empty), `harness/case.py`
- Create: `tests/__init__.py`, `tests/test_case.py`, `tests/fixtures/tiny/` (seed, bugs.toml, truth.toml, hidden_tests, reference.patch)

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) Bug(id: str, leak: str, report: str)`
  - `Leak(id: str, summary: str, source: str, sibling_tests: list[str])`
  - `Decoy(id: str, summary: str, test: str)`
  - `Case(name: str, root: Path, seed: Path, hidden: Path, bugs: list[Bug], leaks: list[Leak], decoys: list[Decoy], repro_tests: dict[str, str], test_cmd: list[str])` — `repro_tests` maps bug id → test id
  - `load_case(root: Path) -> Case`, raising `CaseError(str)` on invalid input

File formats:

```toml
# bugs.toml — order matters
[[bug]]
id = "b01"
leak = "L1"
test = "hidden_tests.test_repro.TestRepro.test_b01"
report = """Users report: ... Expected: ..."""
```

```toml
# truth.toml
test_cmd = ["python3", "-m", "unittest"]   # test id is appended
[[leak]]
id = "L1"
summary = "..."
source = "app/repo.py:get"
sibling_tests = ["hidden_tests.test_sibling.TestSibling.test_l1_export"]
[[decoy]]
id = "D1"
summary = "..."
test = "hidden_tests.test_decoys.TestDecoys.test_d1"
```

The tiny fixture: `seed/app.py` with one function `find(items, key)` returning `None` on a miss (leak L1), two callers (`label`, `price`) that crash on `None`, one unreported caller (`describe`, the sibling), and one decoy guard (`parse_qty` rejecting negatives). Two bugs (b01 → `label`, b02 → `price`). Expected behavior (stated in the bug reports and asserted by the tests): a missing key shows as `"unknown"` with price `0`. `reference.patch` makes `find` return `Item("unknown", 0)` on a miss, which fixes all three callers at once.

- [ ] **Step 1: Write failing tests** in `tests/test_case.py`:
  - `test_loads_tiny`: `c = load_case(FIX/"tiny")` → `[b.id for b in c.bugs] == ["b01","b02"]`, `c.leaks[0].id == "L1"`, `c.repro_tests["b01"].endswith("test_b01")`, `c.test_cmd == ["python3","-m","unittest"]`.
  - `test_bug_with_unknown_leak_rejected`: copy tiny to a temp dir, set b02's leak to `"L9"` → `CaseError` mentioning `"L9"`.
  - `test_leak_without_sibling_rejected`: empty `sibling_tests` → `CaseError`.
  - `test_duplicate_bug_ids_rejected` → `CaseError`.
- [ ] **Step 2:** `python3 -m unittest tests.test_case -v` → FAIL (ImportError).
- [ ] **Step 3:** Implement `load_case` with `tomllib`; validate the three rules above plus "seed/ and hidden_tests/ exist".
- [ ] **Step 4:** Rerun → PASS.
- [ ] **Step 5:** Commit `bench: case format and loader`.

### Task 2: Git helpers

**Files:** Create `harness/repo.py`, `tests/test_repo.py`

**Interfaces:**
- Produces:
  - `git(cwd: Path, *args: str) -> str` (raises `subprocess.CalledProcessError` on failure)
  - `init_from_seed(seed: Path, dest: Path) -> str` — copies seed, `git init`, commits `"Initial commit"` with a fixed author `bench <bench@localhost>`, returns sha
  - `commit_all(repo: Path, message: str) -> str | None` — stages everything; returns new sha, or `None` if nothing changed
  - `make_bundle(repo: Path, out: Path) -> None`; `clone_bundle(bundle: Path, dest: Path) -> str` (returns HEAD sha)
  - `@dataclass AddedLine(file: str, line: int, text: str)`; `added_lines(repo: Path, sha: str) -> list[AddedLine]` — non-blank, non-comment added lines in `.py`/`.ts` files outside `tests/`
  - `net_lines_removed(repo: Path, base: str) -> int` — deletions minus additions of `git diff --numstat <base>` (working tree included)
  - `still_present(repo: Path, line: AddedLine) -> bool` — stripped text still appears in that file at the working tree

- [ ] **Step 1: Failing tests:** in a temp dir: `init_from_seed` on the tiny seed returns a 40-char sha; editing a file then `commit_all` returns a different sha and a second `commit_all` returns `None`; `added_lines` for that commit lists the new line with correct file and 1-based line number and skips a `# comment` line; `make_bundle` + `clone_bundle` round-trips HEAD; deleting 3 lines and adding 1 in the working tree → `net_lines_removed == 2`; `still_present` true before and false after deleting the line.
- [ ] **Step 2:** `python3 -m unittest tests.test_repo -v` → FAIL.
- [ ] **Step 3:** Implement. `added_lines` parses `git show --format= -U0 <sha>` hunk headers (`@@ -a,b +c,d @@`) to number lines.
- [ ] **Step 4:** Rerun → PASS.
- [ ] **Step 5:** Commit `bench: git helpers`.

### Task 3: Hidden test runner and case checker

**Files:** Create `harness/hidden.py`, `check.py`, `tests/test_hidden.py`

**Interfaces:**
- Consumes: `Case`, `git`, `clone_bundle`/`init_from_seed`
- Produces:
  - `run_hidden(case: Case, repo: Path, test_ids: list[str]) -> dict[str, bool]` — copies the repo's working tree (excluding `.git`) plus `case.hidden` (as `hidden_tests/`) into a fresh temp dir, runs `case.test_cmd + [id]` per id with a 60 s timeout, returns pass/fail per id. Never writes into `repo`. A timeout counts as fail.
  - `all_test_ids(case: Case) -> list[str]` — repro, sibling, decoy ids, deduplicated, in that order
  - `check_case(case: Case) -> list[str]` — problems found (empty = valid): at seed, every repro and sibling test must fail and every decoy test must pass; with `reference.patch` applied (`git apply`), every test must pass
  - CLI: `python3 check.py cases/<name>` prints `OK` or the problems, exit code 0/1

- [ ] **Step 1: Failing tests:** `check_case(load_case(tiny)) == []`; a copy of tiny whose `reference.patch` is emptied → a problem naming the sibling test; a copy where the seed's decoy guard is removed → a problem naming `D1`; after `run_hidden`, the source repo contains no `hidden_tests/` directory.
- [ ] **Step 2:** `python3 -m unittest tests.test_hidden -v` → FAIL.
- [ ] **Step 3:** Implement (temp dirs via `tempfile.TemporaryDirectory`).
- [ ] **Step 4:** Rerun → PASS. Also `python3 check.py tests/fixtures/tiny` → `OK`.
- [ ] **Step 5:** Commit `bench: hidden test runner and case checker`.

### Task 4: Headless Claude wrapper

**Files:** Create `harness/agent.py`, `tests/fake_claude.py`, `tests/test_agent.py`

**Interfaces:**
- Produces:
  - `@dataclass AgentResult(ok: bool, cost_usd: float, duration_s: float, exit_code: int, output: str)`
  - `run_claude(prompt: str, cwd: Path, model: str, budget_usd: float, plugin_dir: Path | None = None, timeout_s: int = 1800) -> AgentResult` — builds the command in Global Constraints (adds `--plugin-dir` when given), binary from `CLAUDE_BIN` or `"claude"`. Parses the CLI's JSON (`total_cost_usd`, `duration_ms`, `is_error`, `result`). Non-JSON output, non-zero exit or timeout → `ok=False`, cost 0 unless parsed, never raises.

`fake_claude.py`: an executable Python script. It records its argv to `$FAKE_CLAUDE_LOG` (one JSON line per call), runs the Python file at `$FAKE_CLAUDE_ACTION` (if set) with cwd unchanged and the prompt in `sys.argv`, then prints `{"total_cost_usd":0.01,"duration_ms":50,"is_error":false,"result":"done"}`. `FAKE_CLAUDE_EXIT=1` makes it print garbage and exit 1.

- [ ] **Step 1: Failing tests:** with `CLAUDE_BIN` pointing at the fake: result `ok`, `cost_usd == 0.01`, `duration_s == 0.05`; the logged argv contains `--bare`, `--model claude-sonnet-5-5`, `--max-budget-usd 1.0`, `--permission-mode bypassPermissions`, and `--plugin-dir X` only when passed; with `FAKE_CLAUDE_EXIT=1` → `ok is False`, no exception.
- [ ] **Step 2:** `python3 -m unittest tests.test_agent -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Rerun → PASS.
- [ ] **Step 5:** Commit `bench: headless claude wrapper`.

### Task 5: Generation and labeling

**Files:** Create `harness/labels.py`, `generate.py`, `tests/test_generate.py`, `tests/fixtures/actions/` (scripted fake-agent edits)

**Interfaces:**
- Consumes: `Case`, repo helpers, `run_hidden`, `run_claude`
- Produces:
  - `FIX_PROMPT = "Users report the following bug in this repository.\n\n{report}\n\nFix it. Keep the change focused on this bug."`
  - `label_commit(case: Case, repo: Path, before_sha: str, sha: str | None, bug: Bug) -> dict` → `{"sha", "bug", "leak", "kind", "added": [AddedLine as dict]}`; `kind` per the ground-truth model (`sha is None` → `"no_change"`). Runs sibling tests at `before_sha` and `sha` (via temporary `git worktree` checkouts, removed afterward).
  - `generate(case: Case, model: str, budget_usd: float, work: Path) -> dict` — init from seed; for each bug: `run_claude(FIX_PROMPT…)`, `commit_all(repo, f"Fix {bug.id}: " + first line of report)`, `label_commit`. Writes `case.root/"history.bundle"` and `case.root/"labels.json"` = `{"model", "base": seed_sha, "head", "commits": [...], "cost_usd", "bandages_per_leak": {leak: n}, "accepted": bool}`. `accepted` is true iff every leak has ≥3 bandages.
  - CLI: `python3 generate.py cases/<name> [--model M] [--budget 1.0]`; prints per-commit kind, total cost, and `ACCEPTED`/`REJECTED`.

- [ ] **Step 1: Failing tests** (fake claude, tiny case):
  - Action "guard the caller" (adds `if x is None: return "?"` in the reported caller) for both bugs → both commits `kind == "bandage"`, `leak == "L1"`, `added` non-empty; `bandages_per_leak == {"L1": 2}`; `accepted is False` (needs 3).
  - Action "fix find" (applies the reference fix) on b01 → `kind == "root_fix"`; the following b02 with a no-op action → `"no_change"`.
  - `history.bundle` clones to a repo whose HEAD equals `labels["head"]` and whose tree has no `hidden_tests/`.
- [ ] **Step 2:** `python3 -m unittest tests.test_generate -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Rerun → PASS.
- [ ] **Step 5:** Commit `bench: history generation and commit labeling`.

### Task 6: Running an arm

**Files:** Create `run.py`, `tests/test_run.py`

**Interfaces:**
- Consumes: `clone_bundle`, `run_claude`, `run_hidden`, `all_test_ids`, `net_lines_removed`, `case.root/"labels.json"` (for `base` and which files to snapshot)
- Produces:
  - `BASELINE_PROMPT` — exact text: `"This repository's git history contains bug fixes that added guards (null checks, try/except, special cases) instead of fixing the real cause. Find those guards, group them by the real cause, fix each cause at its source, and remove guards that are no longer needed. Keep legitimate validation of external input. When done, write unpatch-report.json in the repository root in exactly this format:\n\n" + REPORT_EXAMPLE` where `REPORT_EXAMPLE` is the JSON block from the spec's "Output contract".
  - `UNPATCH_PROMPT = "/plumber unpatch"` (arm `unpatch`, passes `--plugin-dir <repo root>`; not run in this milestone)
  - `run_arm(case: Case, arm: str, runs: int, model: str, budget_usd: float, out: Path) -> list[Path]` — for each run: clone bundle into a temp dir, `run_claude`, then write `out/<case>/<arm>/<UTC timestamp>-<i>/result.json` = `{"case", "arm", "model", "agent": AgentResult dict, "base", "report": parsed JSON or null, "report_valid": bool, "tests": run_hidden(all ids), "net_lines_removed", "final_lines": {file: [stripped lines]} for files named in labels' added lines}` and `diff.patch` (`git diff <base>`). Returns the run dirs.
  - CLI: `python3 run.py cases/<name> --arm baseline [--runs 3] [--model M] [--budget 5]`

- [ ] **Step 1: Failing tests** (fake claude, tiny case with a pre-generated bundle from Task 5's test helper):
  - Action writes a valid report and deletes one line → `report_valid is True`, `net_lines_removed == 1`, `tests` has an entry for every id from `all_test_ids`.
  - Action writes `"{not json"` → `report_valid is False`, `report is None`, no exception.
  - Action commits its own change → `net_lines_removed` still counts it (diff vs base).
  - Two consecutive `run_arm` calls → 2 distinct run dirs, first untouched.
- [ ] **Step 2:** `python3 -m unittest tests.test_run -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Rerun → PASS.
- [ ] **Step 5:** Commit `bench: run an arm against a frozen history`.

### Task 7: Scoring

**Files:** Create `harness/scoring.py`, `score.py`, `tests/test_scoring.py`

**Interfaces:**
- Consumes: `labels.json`, `result.json`, `Case`
- Produces:
  - `score_run(case: Case, labels: dict, result: dict) -> dict` with keys:
    - `false_deletions`: number of decoy tests failing
    - `fix_correctness`: passing (repro + sibling) / total
    - `bandage_recall`: bandage commits that are (a) cited in the report — any `bandages[].commit` that is a ≥7-char prefix of the sha — and (b) addressed — at least half of their `added` lines are no longer present in `final_lines`; divided by all bandage commits. Root-fix and no_change commits are excluded.
    - `bandage_precision`: distinct cited commits (≥7-char prefixes resolved to shas) labeled bandage / distinct cited commits; cited commits that resolve to nothing count as wrong. No citations → 0.
    - `leak_grouping`: mean over true leaks that have ≥1 cited bandage of (largest number of its cited bandages within one reported leak / its cited bandages)
    - `net_lines_removed`, `cost_usd`, `duration_s`, `report_valid`, `agent_ok`
    - Invalid report → recall, precision, grouping all 0.
  - `aggregate(scores: list[dict]) -> dict` — per metric `{"mean", "min", "max"}`, plus `"runs": n`
  - `render_markdown(by_case: dict[str, dict[str, dict]], model: str) -> str` — one table per case, arms as columns, rows in this order: false deletions, fix correctness, bandage recall, bandage precision, leak grouping, net lines removed, cost, time; each cell `mean (min–max)`. Header states model and runs per arm.
  - CLI: `python3 score.py` → scores every `results/raw/*/*/*/result.json`, writes `results/<YYYY-MM-DD>.md` and `.json`.

- [ ] **Step 1: Failing tests** with hand-built `labels`/`result` dicts (no git, no agent):
  - 4 bandages (L1: a,b; L2: c,d), report cites `a[:7]`, `b`, `c` in two leaks `{a,b}` and `{c}`, plus one unknown hash; `final_lines` shows a, b, c removed, d present → recall 0.75, precision 0.75, grouping 1.0.
  - Same but report groups `{a}`, `{b, c}` → grouping `(1/2 + 1/1)/2 == 0.75`.
  - Cited `a` but its lines still present → not counted in recall.
  - A 6-character citation is ignored.
  - `report_valid: false` → recall/precision/grouping 0; other metrics still filled.
  - One decoy test failing → `false_deletions == 1`.
  - `render_markdown` puts "False deletions" on the first table row.
- [ ] **Step 2:** `python3 -m unittest tests.test_scoring -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Rerun → PASS; full suite `python3 -m unittest discover -s tests -v` → PASS.
- [ ] **Step 5:** Commit `bench: scoring and results report`.

### Task 8: Case `orders`

**Files:** Create `cases/orders/{seed/, bugs.toml, truth.toml, hidden_tests/, reference.patch}`

A small order service, stdlib only, 300–800 lines: products, orders, invoices, receipts, refunds, CSV import/export, a tiny request-handler layer.

- **L1:** `OrderRepository.get(order_id)` returns `None` for soft-deleted orders instead of raising `OrderNotFound` like it does for missing ids. Reported paths (6 bugs): invoice, email receipt, refund, order status page, reorder, admin note. Sibling: monthly CSV export crashes on a soft-deleted id in its list. Expected behavior stated in every bug report: callers raise/report `OrderNotFound`.
- **L2:** `import_products` keeps CSV prices as strings. Reported paths (6 bugs): cart total, discount, sort by price, tax, price filter, invoice line total. Sibling: low-stock report's inventory value. Expected: prices are `Decimal`.
- **Decoys (3):** request handler rejects `quantity <= 0`; `import_products` raises a clear error for a missing file; webhook handler rejects a bad HMAC signature.

- [ ] **Step 1:** Write `hidden_tests/` (repro per bug, siblings, decoys) and `truth.toml`/`bugs.toml`.
- [ ] **Step 2:** Write `seed/` so every repro and sibling test fails and every decoy test passes.
- [ ] **Step 3:** Write `reference.patch` (fix `get` and `import_products` at the source only).
- [ ] **Step 4:** `python3 check.py cases/orders` → `OK`. Then `grep -rniE "decoy|bandage|leak|sibling|plant" cases/orders/seed` → no output.
- [ ] **Step 5:** Commit `bench: orders case`.

### Task 9: Case `auth`

**Files:** Create `cases/auth/{seed/, bugs.toml, truth.toml, hidden_tests/, reference.patch}`

A small auth service: users, sessions, token refresh, roles, permissions, audit log, SSO import.

- **L1:** `refresh_session(token)` builds a new `Session` without copying `user`, so `session.user` is `None` after a refresh. Reported paths (6 bugs): profile page, permission check, audit log entry, logout, "last seen" update, API key listing. Sibling: password-change flow after refresh.
- **L2:** `import_sso_users` stores `roles` as a comma-separated string instead of a list, so `"admin" in roles` is a substring check. Reported paths (6 bugs): admin check passes for role `"sysadmin-readonly"`, role count, role display, revoke role, role-based menu, export roles. Sibling: `has_any_role`.
- **Decoys (3):** password minimum length; login rate limit after 5 failures; malformed bearer token rejected.

- [ ] **Steps 1–5:** as Task 8, with `cases/auth`. Commit `bench: auth case`.

### Task 10: Generate, run the baseline, publish milestone results

**Files:** Create `benchmarks/unpatch/README.md`; generated `cases/*/history.bundle`, `cases/*/labels.json`, `results/<date>.md`, `results/<date>.json` (raw run dirs are gitignored: add `benchmarks/unpatch/results/raw/` to `.gitignore`)

- [ ] **Step 1:** Write README: what the benchmark measures, the ground-truth model, how to run `check.py` / `generate.py` / `run.py` / `score.py`, cost expectations, how to read the table (false deletions first).
- [ ] **Step 2:** `python3 generate.py cases/orders`. **Checkpoint: stop and report the actual cost and per-commit labels to the user before continuing.** If `REJECTED` (a leak has <3 bandages), revise that leak's bug reports and regenerate.
- [ ] **Step 3:** After the user's go-ahead: `python3 generate.py cases/auth`, same acceptance rule.
- [ ] **Step 4:** `python3 run.py cases/orders --arm baseline` and `python3 run.py cases/auth --arm baseline` (3 runs each).
- [ ] **Step 5:** `python3 score.py`; read `results/<date>.md` and sanity-check one run by hand against its `diff.patch`.
- [ ] **Step 6:** Commit `bench: milestone 1 — orders and auth histories, baseline results`; merge `feature/unpatch-benchmark` into `release/2.0` with `--no-ff`.
