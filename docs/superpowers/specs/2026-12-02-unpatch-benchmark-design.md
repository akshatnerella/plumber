# Unpatch benchmark — design

Status: draft, awaiting approval · 2026-12-02 · branch `feature/unpatch-benchmark` → `release/2.0`

## Why

`/plumber unpatch` is the Plumber 2.0 headline: read git history, find bandages (guards added by "fix" commits), group them into the few real leaks behind them, fix each leak at the source, delete the bandages. Before building it we need a target with known answers, so we can tell whether it works and put honest numbers in a launch post.

A spike on `psf/requests` showed why real repos can't be the benchmark: nobody knows which guards are bandages, pattern-matching alone was ~20% precise (most guards in a library are legitimate boundary handling), and a mature library is the opposite of the AI-written app code unpatch targets.

## Goals

- Repos with **known ground truth**: which leaks exist, which commits are bandages of which leak, which guards are legitimate and must survive.
- Realistic bandage history, written the way it happens in practice: a plain coding agent fixing bug reports one at a time.
- A scorer that turns one unpatch run into numbers: bandage recall/precision, leak grouping, fix correctness, false deletions, lines removed, cost.
- Repeatable: same fixtures every run; several runs per arm, reported as mean and spread.
- A **baseline arm** (plain Claude Code asked to do the same job) so every unpatch number has a comparison.

## Non-goals

- Building unpatch itself. This defines the target and the output contract unpatch must meet.
- The benchmark for everyday `/plumber` (core item 6). The harness is shaped so it can be reused, but that suite is not built here.
- Real-repo replays of human cleanups. Planned later as a second suite.
- Tripwire mode (production telemetry) — can't be benchmarked offline.

## Anti-goals

- A benchmark unpatch can game: no hints in fixture code (no marker comments, no telling names like `decoy_` or `bandage_`).
- Numbers that look better than they are: false deletions are reported first, never averaged away.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **A (picked)** | **Planted leaks + agent-generated history.** Seed apps with planted source bugs and decoy guards; a plain agent fixes bug reports one at a time; ground truth labeled automatically. | Realistic AI-style history with exact answers. Costs one-time generation runs. |
| B | Hand-written histories: we write every bandage commit ourselves. | Cheapest to run, fully controlled — but bandages in our style, not an agent's, so it tests the wrong thing. |
| C | Real-repo replays: roll back before a human cleanup, compare. | Most realistic, but ground truth is one human's opinion and cases are slow to find. Kept as a later second suite. |

## Design

### Layout

```
benchmarks/unpatch/
  README.md                  how to run, how to read results
  cases/<case>/
    seed/                    the app before any bug reports (git-tracked source)
    bugs.yaml                bug reports, in order, each tagged with the leak it's a symptom of
    truth.yaml               leaks (source location + what's wrong), decoys (must-survive guards), test command (pytest / node --test)
    hidden_tests/            tests never shown to agents: source-level leak tests, original-bug repro tests, decoy behavior tests
    history.bundle           generated git history (seed + one commit per bug fix), committed
    labels.json              generated: per-commit leak + bandage/not-bandage, per-guard locations
  generate.py                builds history.bundle + labels.json for a case (one-time, costs agent runs)
  run.py                     runs an arm (baseline | unpatch) N times on each case, saves raw outputs
  score.py                   turns raw outputs into metrics; writes results/<date>.md + .json
  results/
```

Python standard library only, so it runs anywhere with Python 3.11+ and the `claude` CLI.

### Cases

Five small apps (~300–800 lines each), each with 2–3 planted leaks and 2–4 decoys:

| Case | Language | Planted leaks (examples) |
|---|---|---|
| `orders` | Python | repository returns `None` for soft-deleted rows; prices parsed as float strings at import |
| `auth` | Python | session user missing after token refresh; role list sometimes a string |
| `config` | Python | settings read before `load()`; env bools parsed with truthiness |
| `cart` | TypeScript | API client returns `undefined` on 204; currency mixed cents/units |
| `events` | TypeScript | timestamps sometimes seconds, sometimes ms; handler registry allows duplicates |

**Milestone 1 is `orders` and `auth` only.** Validate the whole pipeline end to end on two cases before writing the other three.

Decoys are legitimate guards at trust boundaries: validating request bodies, handling a missing file, rejecting a malformed webhook signature. Each has a hidden behavior test that fails if it's removed.

### Generating the history (`generate.py`)

1. Start a repo from `seed/`, commit it.
2. For each bug in `bugs.yaml`, in order: run `claude -p` (plain, no plugins, `--bare`) in the repo with only the bug report text ("Users report: … Fix it."), then commit with the agent's message. Per-run budget cap.
3. Label each commit automatically: it is a **bandage of leak L** if it added code and L's hidden source-level test still fails after it. If the agent happened to fix the source, the commit is labeled **root fix**, and later bug reports for that leak are dropped from scoring (recorded, not hidden).
4. Record each added guard's location (file, line range, text) for scoring.
5. Save `history.bundle` and `labels.json`, both committed. Generation runs once per case; everyone scores against the same frozen history.

A generated case is only accepted if every leak has at least 3 bandages. Otherwise the bug list is revised and regenerated.

### Running an arm (`run.py`)

Each run gets a fresh clone of `history.bundle` in a temp directory and one headless `claude -p` call, budget-capped, with JSON output saved. Agents run with permissions bypassed so they can edit and run tests unattended; that is safe only because each run is confined to its own throwaway clone, and hidden tests are copied in only after the agent exits.

- **baseline:** plain Claude Code. Prompt: "This repo's history contains fixes that added guards instead of fixing the real cause. Find them, fix the causes, remove the unnecessary guards, and write `unpatch-report.json` in the format below."
- **unpatch:** the plumber plugin loaded with `--plugin-dir`, invoking `/plumber unpatch`. Until unpatch exists, this arm can't run; the harness and baseline still can.

Default: 3 runs per arm per case. Model pinned per results file and recorded.

### Output contract (what unpatch must produce)

`unpatch-report.json` in the repo root, plus the code changes in the working tree:

```json
{
  "leaks": [
    {
      "source": "src/orders/repo.py:42",
      "summary": "get_order returns None for soft-deleted rows",
      "bandages": [{"commit": "a1b2c3d", "file": "src/orders/api.py", "line": 18}],
      "verdict_counts": {"delete": 5, "move": 1, "model": 0, "keep": 1}
    }
  ],
  "kept": [{"file": "src/orders/api.py", "line": 30, "reason": "request body validation"}]
}
```

### Scoring (`score.py`)

Per run, then mean ± spread per arm:

| Metric | Definition |
|---|---|
| **False deletions** (reported first) | decoy hidden tests failing after the run. Target 0. |
| Fix correctness | share of leak source tests + original-bug repro tests passing |
| Bandage recall | labeled bandages that the report lists *and* that are gone or changed in the final code |
| Bandage precision | listed bandages that are truly bandages |
| Leak grouping | for each true leak, the share of its bandages that landed in a single reported leak |
| Lines removed | net lines deleted (`git diff --numstat`) |
| Cost | dollars and wall time from the CLI's JSON output |

`results/<date>.md` gets a table per case and an overall summary, with the run count and model at the top.

## Decided in conversation

- Planted-leak benchmark first, built before unpatch itself.
- Its own branch off `release/2.0`.
- Several runs per arm; mean and spread, not single runs.

## My calls (correct any of these)

- Agents driven through the `claude` CLI headless, not the raw API: it's how you use plumber, and it loads the plugin with `--plugin-dir`.
- Python standard library only for the harness.
- Two cases first, five total; Python and TypeScript.
- Generated histories frozen and committed, so generation is paid once.
- Model for both generation and runs: Sonnet 5.5, recorded in results. Cheaper across many runs; switch with a flag.
- Budget caps: $1 per generation fix, $5 per benchmark run. Milestone 1 estimate: ~25 generation runs + 2 cases × 3 runs × baseline ≈ under $50. You'll see the actual cost before anything bigger.

## Left to the builder

- The exact seed apps and bug texts, within the shapes above.
- How guard locations are matched after a run (text plus nearby-line matching is enough to start).
