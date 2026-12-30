---
name: verdict-triage
description: 'Unblock a commit or push that `gauntlet verdict` refused — read the [BLOCK]/[WARN] lines, find the cause gate by gate, apply the fix that keeps the gate meaningful, and re-run the verdict. Use whenever a git hook prints "Verdict: FAIL", a commit or push is rejected by the pre-commit or pre-push hook, or the user says "o commit foi bloqueado", "the hook is blocking", "verdict failed", "why can''t I commit", "o push não passa".'
user-invocable: true
---

# verdict-triage — from a blocked commit to a passing verdict

Goal: the commit or push goes through because its cause was fixed, never
because the gate was skipped. The gates live in `src/gauntlet/gates.py`
(rule-pack kinds at the bottom) and are specified in `docs/ENGINE.md`
(`gauntlet verdict`); if this skill and ENGINE.md disagree, ENGINE.md
wins.

## When to use

The pre-commit hook (`gauntlet verdict --stage precommit`, judging the
**staged** changes) or the pre-push hook (`--stage prepush`, judging the
commits being pushed, i.e. `@{u}...HEAD`, else `HEAD~1..HEAD`) printed
`Verdict: FAIL`. Each output line reads
`[PASS|BLOCK|WARN|GUIDE] (<strictness>) <gate-id>: <message>`; only
`BLOCK` lines stop the commit. `WARN` lines come from soft gates: weigh
them, don't silence them. `GUIDE` means nothing was checked: following
that rule is up to you.

## Steps

1. **Reproduce.** Run the same stage by hand: `gauntlet verdict --stage
   precommit` (or `prepush`). Add `--json` if you need to parse it.
2. **Find each `BLOCK` line's gate** in the table below and locate the
   cause with its "how to find it" column.
3. **Fix the cause** with the fix in the table. If the fix is outside the
   task at hand (another session's file, another feature's spec), stop
   and tell the user what blocks and whose it is — don't edit it.
4. **Re-run** the verdict until it says `Verdict: PASS`, then retry the
   commit or push exactly as before, hooks included.

## Built-in gates (hard by default)

| Gate | Blocks when | How to find it | Fix that keeps the gate meaningful |
|---|---|---|---|
| `phase-order` | a source file changed while no feature was in the `implement` phase; on push, each commit is judged by the state it was made with | `core/state.json`: no feature in `implement`; on push the message names the commits | take the change through the lifecycle (`gauntlet specify` … `gauntlet approve`, approvals by the user). If it belongs to a finished feature, reopening that one is also the user's call. Never fake an approval or edit `state.json` by hand |
| `approved-documents` | an approved `spec.md`, `plan.md` or `tasks.md` of an unfinished feature changed or was deleted since its approval (checking boxes does not count) | the message names the documents; `git diff` or `git log -p` on them shows the change | an accidental edit: restore the approved text; an intended one: show the user the change, and only on their word run the `gauntlet reapprove` command it names |
| `clarifications-resolved` | the literal clarification marker appears in **any** `specs/**/*.md` on disk — tracked or not, any feature, notes included | `grep -rln "NEEDS CLARIFICATION" specs/` | resolve the open question in that document, or reword a note that merely quotes the marker; a freshly generated template of another feature also counts — ask its owner to fill it in |
| `task-diff-sync` | a source file changed and some feature in `implement` has no `- [x]` in its `tasks.md` | features in `implement` in `core/state.json`; their `tasks.md` | check off the task this change implements (only once its DoD was shown); a feature approved but not started blocks every source commit — tell the user |
| `constitution-compliance` | `requires_tests: true` in the constitution's front matter, a source file changed, and no changed path contains `test` | `git diff --cached --name-only` | add or update the real test for the change; never touch a test file just to satisfy the path match |
| `secret-scan` | an added line matches an AWS key id, a private-key header, or `api_key`/`secret`/`token`/`password` followed by `:` or `=` and 8+ token characters | `git diff --cached \| grep '^+'` and look for those shapes | a real credential: unstage it, remove it from the file (and from history if it was committed), rotate it, load it from the environment; a test fixture: build the value at run time (e.g. by concatenation) so no literal matches |
| `project-checks` | a command under `[checks]` in `themis.toml` exits non-zero, cannot start or exceeds its time limit (push and `gauntlet done` only), or the table is malformed | the message names each failed check and shows its last lines; run that command by hand | fix what the check found; never remove the check, weaken its command or raise the limit just to get through |

"Source file" means any path outside `core/` whose extension is not
`.md`, `.toml`, `.lock`, `.json`, `.yaml` or `.yml`.

## Rule-pack results (ids starting with `GR-`)

They come from `themis/rules/**/*.yaml`. Read the rule's yaml and its
paired `.md` to learn its intent. Only eight kinds are checked by code:

- `commit_message_pattern` — matches `params.pattern` against the subject
  of the **latest existing commit** (`git log -1`), not the one being
  made; at pre-commit a WARN here is about the previous commit.
- `path_requires_companion` — a changed path matched `trigger_globs` but
  none matched `companion_glob`: add the companion (e.g. the ADR the rule
  asks for), not a placeholder.
- `diff_size_limit` — more added + removed lines than
  `max_changed_lines`: split the change into commits that each stand on
  their own, if it really is more than one flow.
- `import_boundaries` — each `file:line` in the message is an added
  import from one layer into a layer it may not depend on. Move the code
  to the layer that owns it, or invert the dependency (an interface in
  the inner layer, implemented outside); never reword the import to
  dodge the pattern. "Invalid import_boundaries params" means the rule's
  yaml is wrong, not the code: fix the rule. If the dependency is really
  wanted, it is the user's call to record it as an exception in
  `docs/architecture.md` and change the rule.
- `toth_freshness` — a changed file is covered by a `toth/` flow document
  that the change does not include. Read the document against the new
  code; update what changed, and refresh its `verified_at` either way, in
  the same commit. Never widen or drop `covers` just to silence it.
- `toth_references` — a flow document cites a file or symbol that no
  longer exists, a `covers` glob or `tests` path matches nothing, or its
  front matter is unreadable. Fix the document to describe the code as it
  is now (map again where the flow changed).
- `toth_index` — run `gauntlet toth index` and commit `toth/README.md`.

- `handoff_log_required` — a task was checked off and that feature's
  `progress.md` did not change. Write the handoff entry for the task.

Every other kind reports `GUIDE` with "no automated checker": it is
guidance the agent follows by reading the rule.

## Relaxing a gate

Only when the user decides to, never on the agent's judgment. The change
is an override in `themis.toml`:

```toml
[gates]
# TEMPORARY (<date>): <why the gate is wrong here>. Remove this entry
# <the condition, e.g. "in the commit that checks off task A">.
task-diff-sync = "soft"
```

A soft gate still runs and prints `WARN`. Remove the override when its
condition is met, in that same commit.

## Never

- `git commit --no-verify`, `git push --no-verify`, deleting or editing
  the hooks in `.git/hooks/`, or setting `core.hooksPath` elsewhere.
- Editing `core/state.json` by hand, or approving (or re-approving) a
  document for the user.
- Writing a placeholder test, ADR or checkbox only to turn a gate green.

## Done when

`gauntlet verdict` for the same stage prints `Verdict: PASS` and the
commit or push went through its hook.
