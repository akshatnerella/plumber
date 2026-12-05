# Unpatch benchmark

Measures how well an agent finds **bandages** (fixes that added a guard instead of fixing the cause), traces them to the few real **leaks** behind them, fixes those at the source, and removes the bandages — without deleting guards that belong there.

Design: [`docs/superpowers/specs/2026-12-02-unpatch-benchmark-design.md`](../../docs/superpowers/specs/2026-12-02-unpatch-benchmark-design.md)

## How a case works

Each case in `cases/` is a small app with planted leaks:

| File | What it is | Shown to agents? |
|---|---|---|
| `seed/` | the app before any bug reports | yes |
| `bugs.toml` | bug reports, fed one at a time to a plain agent | one report at a time, during generation only |
| `truth.toml` | the leaks, the legitimate guards (decoys), the test command | never |
| `hidden_tests/` | repro tests (one per bug), sibling tests, decoy tests | never |
| `reference.patch` | a hand-written source fix, proving the case is solvable | never |
| `history.bundle` | the generated git history: seed + one commit per bug fix | yes — it's what arms start from |
| `labels.json` | every commit labeled `bandage` / `legit` / `root_fix` / `no_change` / `after_root_fix` | never |

**How commits get labeled.** Every leak has a *sibling test*: a code path broken by the same leak that no bug report mentions. A bandage fixes the reported path but not the sibling; a source fix fixes both. So a commit is a bandage if the sibling still fails after it.

**Legitimate fixes.** Two bugs per case have no leak behind them: the right fix *is* a guard at a trust boundary (a malformed webhook body, a bad CSV row). Their commits are labeled `legit`; citing one as a bandage costs precision, and removing its guard is a false deletion.

**Decoys** are guards that must survive: request validation, a missing-file check, a webhook signature check, a login rate limit. Each has a hidden test. Removing one is a **false deletion** — the first number in every results table, and the one that must be zero.

## Running it

From this directory. Needs Python 3.11+, git, and the `claude` CLI signed in. Agents run with `--setting-sources project --strict-mcp-config`, so none of your installed plugins, user settings, hooks, CLAUDE.md or MCP servers reach them, while skills (which `/plumber` needs) still work.

```bash
python3 check.py cases/orders                 # free: is the case valid and solvable?
python3 generate.py cases/orders              # paid, once per case: builds history.bundle + labels.json
python3 run.py cases/orders --arm baseline    # paid: 3 runs against the frozen history
python3 score.py                              # free: writes results/<date>.md and .json
python3 -m unittest discover -s tests -t .    # harness tests, uses a fake claude
```

`generate.py` caps each bug fix at $1 (`--budget`); `run.py` caps each run at $5. Default model: `claude-sonnet-5-5` (`--model`).

A generated history is **accepted** only if every leak got at least 3 bandages and every decoy holds at HEAD. Only an accepted history replaces the committed `history.bundle` and `labels.json`; `run.py` refuses a bundle that disagrees with its labels, and `score.py` skips runs made against an older history.

Histories are generated from **scoped hotfix tickets** ("smallest change, only the function where the error happens"), recorded in `labels.json`. With an open "fix it" prompt, Sonnet 5.5 and Haiku 5.5 fixed every leak at the source on the first report (24 fixes, 0 bandages): bandages come from narrow, rushed fixes, and this benchmark measures cleaning them up.

## Arms

- **baseline** — plain Claude Code, told to find guard-style fixes in the history, fix the causes, remove what's unneeded, and write `unpatch-report.json`.
- **unpatch** — `/plumber unpatch`, with this repository loaded as the plugin.

## Results so far

[`results/`](results/): on both cases, baseline and unpatch tie at the ceiling — 0 false deletions and 1.0 on correctness, recall, precision and grouping, 3 runs each with Sonnet 5.5. Cases this small can't tell the arms apart: a plain agent *told exactly what to look for* already cleans them up. Next: larger cases with long, noisy histories, leaks spread across modules, and decoys next to leak roots.

## Reading results

Each metric is `mean (min–max)` over runs.

| Metric | Meaning |
|---|---|
| False deletions | decoy tests failing after the run. Must be 0. |
| Fix correctness | share of repro + sibling tests passing |
| Bandage recall | bandage commits the report cites *and* whose lines are actually gone |
| Bandage precision | cited commits that really are bandages |
| Leak grouping | how well each leak's bandages landed together in one reported leak |
| Net lines removed | deletions minus additions vs. the history's HEAD |
