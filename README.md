<p align="center">
  <img src="assets/plumber.png" width="200" alt="Plumber">
</p>

<h1 align="center">Plumber</h1>

<p align="center">
  <em>An idiot admires complexity, a genius admires simplicity.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/github/stars/akshatnerella/plumber?style=flat-square&color=1a1a2e&label=stars" alt="Stars">
  <img src="https://img.shields.io/badge/works%20with-10%20agents-1a1a2e?style=flat-square" alt="Works with 10 agents">
  <img src="https://img.shields.io/badge/license-MIT-1a1a2e?style=flat-square" alt="MIT">
</p>

---

Your AI agent doesn't fix bugs. It patches them. Conditionals on top of conditionals, error handling for things that shouldn't happen, complexity added to fight existing complexity. Every ticket gets a bandage. The pipe keeps leaking.

**Plumber fixes the pipe.**

## Benchmarks

5 tasks. Same model. Same prompt. Vanilla vs Plumber.

| Task | LOC Δ | Conditions Δ | Token Δ |
|------|:-----:|:------------:|:-------:|
| Request handler | -18% | -25% | +22%† |
| Retry with backoff | — | — | -14%† |
| Config loader | — | — | +1.1% |
| Multi-format export | +27% | -25% | +1.2% |
| Logging decorator | +30% | — | +1.2% |
| **Total** | **+12%** | **-18%** | **~+1.2%‡** |

† Tool-call anomalies distorted these runs. ‡ Average of the clean runs (03–05).

Plumber wrote **more lines** overall, not fewer. Branches went from 17 to 14 (**-18%**), all of it in the request handler and export tasks; the other three tied. Token cost on the clean runs is about 1%. Each task was run once, so read these as case studies, not statistics.

The biggest wins aren't in the table: sentinel variables eliminated, catch-all exceptions replaced with specific ones, hardcoded lists replaced with formulas, booleans parsed safely. See [benchmarks/](benchmarks/) for full case studies.

## Before / after

**The null crash**

You report a null crash. Your agent adds three null checks.

```python
def get_user_name(user):
    if user is None:
        return "Unknown"
    if not hasattr(user, 'name'):
        return "Unknown"
    if user.name is None:
        return "Unknown"
    return user.name
```

Plumber finds the unauthenticated route that should never have passed null here and kills it at the source.

```python
# plumber: fixed the route guard — null shouldn't reach this function
def get_user_name(user):
    return user.name
```

---

**The copy-paste guard**

The same check ends up in every function because nobody fixed the caller.

```python
def send_email(user):
    if not user.email_verified:
        return
    ...

def send_notification(user):
    if not user.email_verified:
        return
    ...

def send_sms(user):
    if not user.email_verified:
        return
    ...
```

Plumber puts one guard where it belongs and removes the rest.

```python
# plumber: @require_verified_email on the route — unverified users never reach these
def send_email(user): ...
def send_notification(user): ...
def send_sms(user): ...
```

---

**The phantom try/except**

Your agent wraps everything in try/except just in case.

```python
def get_config(key):
    try:
        return config[key]
    except KeyError:
        return None
    except TypeError:
        return None
    except AttributeError:
        return None
```

Plumber uses the one line the stdlib already provides.

```python
def get_config(key):
    return config.get(key)
```

---

**The isinstance chain**

Your agent makes a function accept "anything" instead of fixing what calls it.

```python
def process(data):
    if isinstance(data, str):
        data = json.loads(data)
    elif isinstance(data, bytes):
        data = json.loads(data.decode())
    elif isinstance(data, list):
        data = {"items": data}
    return transform(data)
```

Plumber normalizes at the boundary and keeps the function clean.

```python
# plumber: deserialize at the API layer — process() only ever sees a dict
def process(data: dict):
    return transform(data)
```

## How it works

Type `/plumber <task>` and hand it the job. In Claude Code it runs as its own agent, starting fresh with just your task and the rules, so a long conversation can't crowd them out. It:

1. **Walks upstream** from the symptom to where the bad value starts, and checks every other reader of that source.
2. **Shows its evidence** before editing: root cause with `file:line`, the sibling paths, patch or redesign, what gets deleted, blast radius.
3. **Stops before big changes**: more than 5 files or a public interface, and it proposes instead. `/plumber go <task>` approves.
4. **Fixes at the source**, removes the guards that become unnecessary, and runs your tests.
5. **Reviews its own diff** for patchwork before it reports back.

On a toy repo with an existing bandage, asked to fix a crash in one function: plain Sonnet 5.5 patched that function 3 times out of 3; `/plumber` fixed the shared source and removed the old bandage 3 times out of 3.

Underneath, it runs this ladder:

```
1. What is the actual problem?         (not the symptom)
2. Is this patch covering a design flaw?   → fix the design
3. Adding complexity to fight complexity?  → redesign
4. Handling cases that shouldn't exist?    → delete them
5. What can be removed?                → strip it
6. Simple or just compact?             short ≠ simple
7. Write the minimum. Refactor. Repeat.
```

Redesigns are marked `plumber:` so they read as intent, not accident.

## Install

**Claude Code**
```
/plugin marketplace add akshatnerella/plumber
/plugin install plumber@plumber
```

For Codex, Cursor, Windsurf, Cline, Kiro, Copilot, OpenCode, and more — see [INSTALLATION.md](INSTALLATION.md).

## Commands

One command. The first word picks the mode.

| Command | |
|---------|--|
| `/plumber <task>` | Fix at the root, with evidence |
| `/plumber lite <task>` | Do what was asked; flag the cleaner redesign in one line |
| `/plumber ultra <task>` | Diagnose only, and question whether the problem should exist |
| `/plumber go <task>` | Fix, with a big redesign approved up front |
| `/plumber review` | Flag patchwork in the current diff |
| `/plumber audit` | Scan the whole repo for accumulated patches |
| `/plumber unpatch` | Undo the bandages in your git history (below) |

`/plumber ultra` for when the codebase has wronged you personally.

## `/plumber unpatch`

Every "fix" that added a null check, a try/except or a special case where the symptom showed left a bandage, and the leak behind it is still there. Unpatch reads your git history, finds the guards that fix commits added and that are still in the code, gives each one a verdict (**delete**, **move** to the boundary, **model** the state explicitly, or **keep**), groups the bandages by the real cause, fixes each cause once, and removes its bandages. Validation at trust boundaries, data-loss protection and security checks are always kept.

```
/plumber unpatch                    # find, fix, clean up; changes left uncommitted for review
/plumber unpatch report             # just the findings
/plumber unpatch since 2026-01-01 src/billing
```

It writes `unpatch-report.json` (every leak, the commits that bandaged it, every guard kept and why) and ends with one line: `<B> bandages in <C> fix commits → <L> leaks · <K> guards kept · <N> lines removed`.

It's measured in [benchmarks/unpatch/](benchmarks/unpatch/). Honest status: on the two small cases so far, `/plumber unpatch` and a plain agent given an expert cleanup prompt both score perfectly — what unpatch adds today is that you don't have to write that prompt, plus the verdicts, the kept-guard reasons and the stop line. Harder cases are next.

## Upgrading from 1.0

- **One command.** `/plumber-review` → `/plumber review`, `/plumber-audit` → `/plumber audit`, `/plumber-diagnose` → `/plumber ultra <task>`. `/plumber-help` → `/plumber` with nothing after it.
- **Claude Code: `/plumber` now does the work** as its own agent instead of switching your conversation into a mode, and Claude no longer loads it on its own. For the 1.0 always-on behaviour, copy [`AGENTS.md`](AGENTS.md) into your project's `CLAUDE.md`.
- **Intensity is per request** (`/plumber lite …`, `/plumber ultra …`). There is no session-wide `off`: in OpenCode the rules are always on while the plugin is installed.

## Contributing

Two files are the source: [`src/rules.md`](src/rules.md) (the ruleset) and [`src/request.md`](src/request.md) (how one `/plumber` run works). The Claude Code skill and every other agent's copy are generated from them: edit those, then run `node scripts/sync.mjs`. CI fails if a copy is out of sync.

---

[MIT](LICENSE)
