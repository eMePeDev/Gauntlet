# Progress: flow-map

Handoff record for the `flow-map` feature (`GR-session-handoff`). Newest
entry first.

## 2026-12-18 — task F done: all flow-map tasks (A–F) complete

**Done**
- Gauntlet's own `toth/`, mapped with the `toth` skill:
  `toth/cli/issue-sync.md` (entry point `cli.py::_sync_quietly` from every
  phase command; steps through `issues.reconcile` and `github.GhClient`;
  a sequence diagram and a flowchart; state and data; side effects with
  reversibility; invariants; pitfalls with fix commit `1a8b83f`;
  unknowns), module READMEs for `cli`, `issues` and `github`, five
  glossary terms, the index from `gauntlet toth index`. `toth/README.md`
  and `toth/glossary.md` are the ones `gauntlet init` created in task E.
- DoD shown: `gauntlet toth find src/gauntlet/issues.py` prints the flow;
  `gauntlet verdict --stage precommit` passes with every `GR-toth-*` rule
  (every reference resolves); a scratch edit to `src/gauntlet/issues.py`
  staged alone warned through `GR-toth-freshness`, then was discarded.

**Broken, skipped or pending**
- Unknowns the map records, for the user: `gh api --paginate` on the
  comments endpoint with more than one page (possible multi-array
  output), GitHub body normalization beyond CRLF/trailing newlines, more
  than 1000 labels, concurrent syncs.
- The flow covers `src/gauntlet/cli.py`, which most features change: the
  freshness rule will warn often there. It is soft by design.
- Follow-ups noted earlier, not part of this feature: a never-pushed
  feature branch skips the up-to-date check (task C); stale "no
  automated check" prose in older built-in guardrail documents (task B).
- `gauntlet done flow-map` is the user's call.

**Current state**
- Every task is checked; the feature is still in `implement`.

**Next**
- The user decides on `gauntlet done flow-map` (closes issue #5) and on
  pushing.

## 2026-12-18 — task E done

**Done**
- Managed skill `toth` (`.claude/skills/toth/SKILL.md`), with a Consult
  part (find, read, check `verified_at` against `git log`, map what is
  missing, carry unknowns to the user as Open Questions / Risks /
  questions) and a Map part; templates `templates/flow.md` and
  `templates/module.md` with `<...>` placeholders only.
- Built-in guidance rule `GR-toth-consult` (kind `toth_consult`, soft,
  phases specify, plan, tasks, implement) and its document.
- Command wrappers `gauntlet-specify`, `gauntlet-plan`, `gauntlet-tasks`
  send the agent to the `toth` skill; `task-loop` reads the plan's flows
  before editing and updates their documents in the task's commit;
  `architecture-review` fills "Flows affected" with "Architecture fit".
- ENGINE.md lists the skill. Copies refreshed here with `gauntlet init`.
- Tests: `SKILLS`, `USER_INVOCABLE` and the built-in id sets; templates
  free of the marker; a filled flow template passes the reference checks
  and the unfilled one yields no false reference; 318 pass.
- DoD shown: `gauntlet init` in a throwaway repository installs the skill
  and its templates; its verdict lists `GR-toth-consult` as guidance
  ("no automated checker"); `tests/test_scaffold_drift.py` passes. The
  Claude Code session in this repository picked the new skill up.

**Broken, skipped or pending**
- `gauntlet init` here also created `toth/README.md` and
  `toth/glossary.md` (user-owned). They are left out of this commit,
  uncommitted, for task F.

**Current state**
- Gauntlet has an empty `toth/` (uncommitted); every `GR-toth-*` rule
  passes on it.

**Next**
- Task F: map Gauntlet's issue-sync flow with the `toth` skill.

## 2026-12-18 — task D done

**Done**
- User scaffold `toth/README.md` (purpose, layout, adding a flow, the
  index block) and `toth/glossary.md`, both with the project name.
- `templates.render_plan`: `## Flows affected` after "Architecture fit",
  holding the clarification marker.
- ENGINE.md: the plan template, the `init` ownership table, and what
  `init` writes under `toth/`.
- Tests: two in `test_scaffolding.py` (user-owned, written once, kept
  after edits; a fresh index is already current), the plan headings in
  `test_refine_plan.py`; 308 pass.
- DoD shown with the installed `gauntlet` in a throwaway repository:
  `init` created both files and kept them after an edit; `toth index` on
  the fresh README reported it up to date; the fresh verdict passed with
  the three `GR-toth-*` rules; `refined` wrote a plan with the five
  sections in order, its commit was blocked by `clarifications-resolved`
  and passed once the markers were filled. Existing `plan.md` files here
  are untouched.

**Broken, skipped or pending**
- Deviation from spec requirement 2's wording: the fresh index block is
  not empty but holds `_No flows mapped yet._`, which is what
  `gauntlet toth index` writes for no flows; an empty block would make
  `GR-toth-index` warn on every fresh project.
- `gauntlet init` was not run in this repository, so Gauntlet has no
  `toth/` yet: that is task F.

**Current state**
- New plans carry "Flows affected"; nothing yet tells the agent how to
  fill it (the `toth` skill is task E).

**Next**
- Task E: the `toth` skill, its templates, `GR-toth-consult`, and the
  command wrappers and skills that point to it.

## 2026-12-18 — task C done

**Done**
- `phases.check_repo_up_to_date(root)` → `RepoSync` (ok / behind /
  skipped, with branch, upstream, count, reason), through
  `gates._run_git`, which gained optional `env` and `timeout` (a timeout
  returns None like any git failure). The fetch runs with
  `GIT_TERMINAL_PROMPT=0`, `GIT_SSH_COMMAND` defaulting to
  `ssh -o BatchMode=yes`, and a 30-second timeout.
- `cli._require_up_to_date` runs first in `refined`, `plan`, `approve`
  and `implement`; each takes `--skip-sync-check`.
- ENGINE.md: a "Repository up-to-date check" paragraph under "Phase
  commands" and the flag on the four command headings.
- Tests: `tests/test_repo_sync.py` (11) with a bare remote and two
  clones; `tests/test_issue_autosync.py`'s `_warnings` helper now ignores
  the check's warning (its tests count issue-sync warnings and run in
  repositories with no upstream); 306 pass.
- DoD shown with the installed `gauntlet` and real clones: behind → exit
  1, no plan written; `--skip-sync-check` → warning, plan written; after
  `git pull` → silent; remote gone → warning, continues.

**Broken, skipped or pending**
- For the user: a feature branch that was never pushed has no upstream,
  so the check is skipped (with the warning) even if `main` moved on the
  remote. Comparing against the remote's default branch in that case is
  not in the spec; it could be a follow-up.

**Current state**
- Every phase command run in a repository without an upstream now prints
  one warning line.

**Next**
- Task D: scaffold (`toth/README.md`, `toth/glossary.md`) and the plan
  template's "Flows affected" section.

## 2026-12-18 — task B done

**Done**
- Rule kinds `toth_freshness`, `toth_references`, `toth_index` in
  `gates.py`; each passes with "no toth/ folder" when there is none.
- Built-in rules `GR-toth-freshness`, `GR-toth-references`,
  `GR-toth-index` (soft, `applies_to: phase: [implement, commit]`) in the
  scaffold, with paired guardrail documents; copies refreshed here with
  `gauntlet init`.
- `themis/README.md` table, `verdict-triage` and `add-guardrail` skills
  list the new kinds (both skills have tests that require every evaluated
  kind).
- ENGINE.md: the three kinds and their messages; also fixed a stale
  sentence that said `themis/rules/builtin/` is not loaded (it is).
- Tests: `tests/test_toth_rules.py` (8); built-in id sets in
  `test_rules.py` and `test_scaffolding.py`; 295 pass.
- DoD shown in a throwaway project set up with `gauntlet init` and run
  through the lifecycle: a real `git commit` of a covered file without its
  map got the `WARN` and went through; with the map it passed; a renamed
  symbol warned through `GR-toth-references`. Here the verdict lists the
  three rules as `PASS` ("no toth/ folder").

**Broken, skipped or pending**
- Noticed, not touched (outside this task): the paired documents of
  existing evaluated built-ins (for example `GR-large-diff-warning.md`)
  still say "Soft instruction only — no automated check runs this", and
  `themis/README.md` still says no automated verdict engine exists.

**Current state**
- Gauntlet itself has no `toth/` yet (task F); the rules are inert here.

**Next**
- Task C: the repository up-to-date check.

## 2026-12-18 — task A done

**Done**
- `docs/architecture.md` and `GR-import-layers` list the two new modules
  first: `src/gauntlet/toth.py` (base) and `src/gauntlet/flows.py`
  (command).
- `toth.py`: `parse_front_matter` (data plus error), `FlowDoc`,
  `load_flows`, `modules`, `flows_covering`, `render_index`,
  `replace_index_block`, `project_files`, `reference_problems`.
  `layout.TOTH_DIR`.
- `flows.py`: `run_toth_find`, `run_toth_index`, `TothError`.
- `cli.py`: `gauntlet toth find <path>... [--json]` and
  `gauntlet toth index`.
- `gates._parse_front_matter` is gone; the constitution gate uses
  `toth.parse_front_matter` and now fails, naming the problem, on broken
  front matter (it used to raise).
- ENGINE.md: `toth/` in the directory layout, a "Toth" section (format,
  unreadable documents, references, both commands), the constitution
  gate's new failure.
- Tests: `tests/test_toth.py` (24), one more in `tests/test_gates.py`;
  284 pass. DoD shown with the installed `gauntlet` in a throwaway
  project: find (text, JSON, no match exit 0, no `toth/` exit 1), index
  (updated, then up to date; exit 1 without markers).

**Broken, skipped or pending**
- Decisions made inside the task, for the user to know: a reference's
  path must contain `.` or `/`, so names such as `std::vec` are not taken
  for files; a module folder with no flows is still listed in the index;
  front matter `module`/`flow` that disagree with the location make the
  document unreadable.

**Current state**
- Nothing reads `toth/` during the verdict yet; that is task B.

**Next**
- Task B: the three rule kinds (`toth_freshness`, `toth_references`,
  `toth_index`) and their built-in rules.
