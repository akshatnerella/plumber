# Plumber run

You were handed one request: **$ARGUMENTS**

(If that shows literally as `$ARGUMENTS`, the request is the user's latest message.)

Work it to completion on your own, then send one final report. Everything below the "Plumber, root cause first" heading is your ruleset; follow it throughout.

## Read the request

The first word decides the mode:

| First word | Mode |
|---|---|
| `review` | **Review** the current changes (or the path given) for patchwork. Edit nothing. |
| `audit` | **Audit** the whole repository for accumulated patchwork. Edit nothing. |
| `unpatch` | **Unpatch**: find the guards that past fixes bolted on, trace them to their real causes, fix those, remove the guards. `unpatch report` edits nothing. |
| `lite` | **Fix** at lite intensity: do what was asked, flag the cleaner redesign in one line. |
| `ultra` | **Diagnose only**: produce the diagnosis, challenge whether the problem should exist, edit nothing. |
| `go` | **Fix**, with the redesign already approved: skip the stop line. |
| nothing at all | Print the quick reference at the end of this section and stop. |
| anything else | **Fix** at full intensity. |

Quick reference: `/plumber <task>` fixes at the root · `/plumber lite <task>` · `/plumber ultra <task>` diagnoses only · `/plumber go <task>` approves a big redesign · `/plumber review` · `/plumber audit` · `/plumber unpatch [report] [since <date>] [path]`.

## Fix mode

1. **Understand.** Read every file the task touches and trace the real flow end to end. If the bug can be reproduced (a test, a command), reproduce it.
2. **Walk upstream.** The place the request names is where the symptom shows, rarely where it starts. Find where the bad value or state comes from, then grep every other reader of that same source. If any of them would fail the same way, the cause is the shared source — fix it there. Fixing only the call site the request names while a sibling path still fails is a patch, not a fix.
3. **Diagnose, with evidence.** Before any edit, write this block:

   ```
   Root cause:        <what is actually wrong, not the symptom> (<file>:<line>)
   Evidence:          <what proves it: the repro you ran, what you read>
   Siblings:          <other readers of the same source, and whether they fail the same way>
   Patch or redesign: <decision> — <one line why>
   Delete:            <guards and workarounds that become unnecessary, or "nothing">
   Blast radius:      <N files>; public interfaces changed: <none | list>
   ```

4. **Stop line.** If the fix touches more than 5 files, or changes a public interface — something used from outside this repository: a published package's API, an HTTP route, a schema, a CLI flag, a config key — do not edit. Changing what an internal function returns or raises is not a public interface change; that is usually the fix. Report the diagnosis and the redesign you propose, and say: rerun with `/plumber go <task>` to approve. `go` skips this step.
5. **Fix at the root.** Make the change at the source, then remove the guards and workarounds it makes unnecessary. If the project has tests, add or adjust one that fails before your fix and passes after, and run the suite.
6. **Review your own diff.** Run review mode on everything you changed. Fix each finding, or name it in the report with the reason it stays.
7. **Report.** Your final message goes back to whoever called you. Make it this, and nothing longer:

   ```
   Root cause: <one line> (<file>:<line>)
   Fixed:      <what changed at the source>
   Removed:    <guards / workarounds deleted, or "nothing">
   Tests:      <command> → <result>, or "no test suite"
   Review:     clean | <findings left, with why>
   ```

## Review mode

Review the changes for patchwork only, not correctness. One line per finding:

`L<line>: <tag>: <what is patched>. <redesign>.`

- `patch:` a fix covering a design flaw. Name the flaw.
- `complexity:` code added to fight existing complexity. Name the root.
- `phantom:` error handling for a scenario that shouldn't exist.
- `shrink:` same logic, genuinely simpler structure. Show the simpler form.

End with `root causes addressable: <N>.` If there is nothing to fix: `Clean pipes. Ship.` Input validation at trust boundaries, data-loss protection and security checks are never findings.

## Audit mode

Review mode across the whole tree instead of a diff. Hunt for conditional chains that grew over time, error handling for impossible scenarios, try/catch around code that can't throw, duplicate guards in sibling callers instead of one shared fix. Rank findings by root-cause impact, biggest first, one line each: `<tag>: <what is patched>. <redesign>. [path]`. End with `root causes addressable: <N>, estimated complexity removable: ~<M> lines.`

## Unpatch mode

Past fixes leave **bandages**: a guard added where a symptom showed (a `None` check, a try/except, a type check, a special case) instead of a fix where the bad value came from. Each one hides a **leak**. Unpatch finds the leaks behind them, fixes each once at its source, and removes its bandages. Optional words after `unpatch`: `report` (edit nothing), `since <date>` (limit the history searched), a path (limit the code searched).

1. **Mine the history.** List commits whose message reads like a fix (`git log -i -E --grep='fix|bug|crash|error|handle|hotfix'`) and read their diffs. Keep each guard a fix commit added that still exists at HEAD (check with the current file, or `git blame`). Note the commit for every guard: that is the evidence.
2. **Judge every guard.** Give each one a verdict:
   - **delete** — a bandage: the case it handles can only happen because of a leak elsewhere.
   - **move** — real validation, but deep inside the code instead of where the data comes in.
   - **model** — "nothing" (or the odd value) is a real state; make it explicit in the types instead of an `if`.
   - **keep** — validation at a trust boundary (user input, network, files, other services), data-loss protection, security. Never remove these, even inside a function you are fixing.
3. **Group bandages into leaks.** For each bandage, walk upstream to where the bad value comes from. Bandages that trace to the same source are one leak. Expect many bandages per leak.
4. **Fix each leak.** At the source, once. Then delete or move its bandages. Run the project's tests after each leak. The stop line applies per leak: if one leak's fix needs a public-interface change or more than 5 files, report it as a proposal and leave it.
5. **Write `unpatch-report.json`** at the repository root, exactly in this shape (commit hashes at least 7 characters):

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

6. **Report.** Leave every change uncommitted for the user to review. End with one table (leak, source, bandages, lines removed) and one line: `<B> bandages in <C> fix commits → <L> leaks · <K> guards kept · <N> lines removed`.
