# Implementation Plan: flow-map

**Depends on:** `specs/flow-map/spec.md` (must be refined and approved)

## Approach

Toth is mostly a file format plus the agent instructions that use it; the
engine adds what a format alone cannot do — find, index, three checks and
the repository check. The work splits along the existing layers.

### `toth.py` — the format (base)

A new base module owning everything about `toth/` on disk, with no git and
no project state:

- `TOTH_DIR = "toth"` goes to `layout.py` with the other folder names.
- `parse_front_matter(text) -> (dict, error | None)`: the YAML between
  leading `---` lines. `gates._parse_front_matter` (used by the
  constitution gate) is replaced by it, so there is one parser.
- `FlowDoc` (path, module, flow, title, covers, verified_at, tests, body,
  error) and `load_flows(root) -> list[FlowDoc]`: every
  `toth/<module>/<flow>.md` except `README.md` files; title from the
  `# Flow:` heading.
- `flows_covering(flows, paths) -> list[(FlowDoc, matched_paths)]` with
  `fnmatch`, the same matching the other rule kinds use.
- `render_index(flows) -> str` (modules sorted, flows sorted, linked) and
  `replace_index_block(readme_text, block) -> str | None` (None when a
  whole-line marker is missing), modelled on `issues.merge_block`.
- `reference_problems(root, flow) -> list[str]`: backticked
  `path::symbol` references (regex on `` `([^`\s]+)::([A-Za-z_][\w.]*)` ``;
  for `a.b` the last part is the word searched), `covers` globs matching
  no file, `tests` paths that do not exist. The symbol test is
  `re.search(rf"\b{re.escape(name)}\b", file_text)`.

### `flows.py` — the `toth` subcommands (command)

`run_toth_find(root, paths)` and `run_toth_index(root)` on top of
`toth.py`, raising a small `TothError` for a missing `toth/` or missing
markers. `cli.py` gets a `toth` Typer sub-app with `find <path>...
[--json]` and `index`, printing and mapping `TothError` to exit 1, as the
other commands do.

### Rule kinds (command, `gates.py`)

Three evaluators registered in `_RULE_EVALUATORS`:

- `toth_freshness`: `changed_files(root, mode)`, then for each flow whose
  `covers` matches a changed path, fail unless the flow's own path is
  among the changed files. Message:
  `toth/cli/issue-sync.md covers src/gauntlet/issues.py, changed without it`.
- `toth_references`: every flow's `error` and `reference_problems`.
- `toth_index`: compares the README's block with `render_index`.

All three return `(True, "no toth/ folder")` when there is none, so
adopters that never use Toth see nothing. They ship as built-in rules
`GR-toth-freshness`, `GR-toth-references`, `GR-toth-index` (managed YAML
in `scaffold/managed/themis/rules/builtin/`, `default_strictness: soft`,
`applies_to: phase: [implement, commit]`) with paired user-owned `.md`
documents in `scaffold/user/themis/rules/`, like the existing built-ins.

### Repository check (command, `phases.py`)

`check_repo_up_to_date(root) -> RepoSync` (status `ok` / `behind` /
`skipped`, plus the upstream name, the commit count or the reason),
using `gates._run_git` — the project's git runner, per
`docs/architecture.md`:

1. `rev-parse --is-inside-work-tree` fails → skipped, "not a git repository";
2. `rev-parse --abbrev-ref --symbolic-full-name @{u}` fails → skipped,
   "branch <b> has no upstream";
3. `fetch --quiet <remote>` fails → skipped, "could not fetch <remote>";
4. `rev-list --count HEAD..@{u}` > 0 → behind.

`cli.py` calls it first in `plan`, `refined`, `approve` and `implement`
through one helper `_require_up_to_date(root, skip)`: `behind` prints
"<branch> is <n> commit(s) behind <upstream>: update it first (e.g. git
pull), or pass --skip-sync-check" and exits 1 before anything is
written; `skipped` prints a warning on stderr and continues; each of the
four commands gains `--skip-sync-check`. `approve` is included although
the spec names `implement`: `approve` is the usual way into the
implement phase, and leaving it out would make the check easy to miss.

### Templates and scaffold

- `templates.render_plan`: "## Flows affected" after "Architecture fit",
  with the clarification marker so the plan cannot be approved until it
  is filled (the existing `clarifications-resolved` gate and `refine`
  scan do the rest).
- `scaffold/user/toth/README.md` (purpose, layout, how to add a flow, the
  empty index block between markers) and `scaffold/user/toth/glossary.md`.
- `scaffold/managed/dot-claude/skills/toth/SKILL.md` with the Consult and
  Map parts, and `templates/flow.md` and `templates/module.md` beside it.
  Neither template contains the clarification marker: placeholders are
  `<...>` and HTML comments, so a copied template never blocks a commit.
- A built-in guidance rule `GR-toth-consult` (kind `toth_consult`, soft,
  `applies_to: phase: [specify, plan, tasks, implement]`) with its `.md`.
- Command wrappers `gauntlet-specify.md`, `gauntlet-plan.md`,
  `gauntlet-tasks.md`: one sentence each sending the agent to the `toth`
  skill before drafting. `task-loop` and `architecture-review` skills: the
  steps from spec requirement 12.

### Docs

`docs/ENGINE.md` changes in the same commit as each behaviour: the
`toth/` layout and front matter, `gauntlet toth find|index`, the three
kinds, the plan section, the repository check and `--skip-sync-check`.
`themis/README.md` (managed) lists the new kinds.

### Dogfood

Gauntlet's own `toth/`: `toth/README.md`, `toth/glossary.md`,
`toth/cli/README.md`, `toth/issues/README.md` and the flow
`toth/cli/issue-sync.md` — the issue sync every phase command runs. Its
entry point is `cli.py::_sync_quietly`, so it lives under `cli`, and
`toth/issues/README.md` links to it. Mapped with the new skill, indexed
with `gauntlet toth index`, and the verdict passes with the three rules
on.

### Suggested task slices

- **A. Toth format and commands.** `layout.TOTH_DIR`, `toth.py`,
  `flows.py`, `gauntlet toth find|index`, the front-matter parser
  replacing `gates._parse_front_matter`, `docs/architecture.md` and
  `GR-import-layers` updated for the two new modules, ENGINE.md section.
  Tests for parsing, matching, index rendering and both commands.
- **B. Rule kinds.** The three evaluators, built-in rule YAML and paired
  `.md`, `themis/README.md`, ENGINE.md. Tests per kind: trips on a stale
  map / broken reference / stale index, passes once fixed, passes with no
  `toth/`.
- **C. Repository check.** `check_repo_up_to_date`, `--skip-sync-check`
  on the four commands, ENGINE.md. Tests with a local bare remote: equal,
  ahead, behind (exit 1, nothing written), no upstream and unreachable
  remote (warning, continues), skip flag.
- **D. Scaffold and plan template.** `toth/README.md` and
  `toth/glossary.md` user files, "Flows affected" in `render_plan`,
  ENGINE.md. Tests: `init` writes them once and never overwrites; a fresh
  plan contains the section and the marker.
- **E. The `toth` skill and its wiring.** Skill and templates,
  `GR-toth-consult`, the three command wrappers, `task-loop` and
  `architecture-review` updates, `gauntlet init` to refresh the copies.
  Tests: scaffold drift, the skill listed by `init` (`SKILLS` in
  `tests/test_init_claude.py`), templates free of the marker.
- **F. Dogfood.** Map the issue-sync flow, index it, verdict passes.

## Architecture fit

Checked against `docs/architecture.md` (layered: base → command → cli):

| Module | Layer | New dependencies | Allowed |
|---|---|---|---|
| `src/gauntlet/toth.py` (new) | base | `layout`, `yaml`, stdlib | base → base: yes |
| `src/gauntlet/flows.py` (new) | command | `toth`, `layout` | command → base: yes |
| `src/gauntlet/gates.py` | command | `toth` | command → base: yes |
| `src/gauntlet/phases.py` | command | `gates._run_git` | command → command: yes |
| `src/gauntlet/templates.py` | base | none | — |
| `src/gauntlet/cli.py` | cli | `flows`, `phases.check_repo_up_to_date` | cli → command: yes |

Placement follows "Where things go": the on-disk format in a base module;
the subcommands' behaviour in a command module (a new one, since `toth` is
not an existing command's flow); gate logic in `gates.py`; git through
`gates._run_git`, not a new runner; shipped files in `scaffold/`.

**Architecture change for your approval:** the two new modules must be
added to the Layers table of `docs/architecture.md` (`toth.py` to base,
`flows.py` to command) and to `GR-import-layers`' `layers`, in task A
before any code imports them. No exception to the dependency rule.

## Flows affected

None mapped yet: `toth/` does not exist before this feature. The flows
this change touches — the phase commands (`plan`, `refined`, `approve`,
`implement`) and `gauntlet verdict`'s rule evaluation — are small and
read in full for this plan; the issue-sync flow is mapped in task F as
the dogfood.

## Affected areas

- New: `src/gauntlet/toth.py`, `src/gauntlet/flows.py`.
- Changed: `src/gauntlet/layout.py`, `gates.py`, `phases.py`,
  `templates.py`, `cli.py`.
- Scaffold: `scaffold/user/toth/{README,glossary}.md`;
  `scaffold/user/themis/rules/GR-toth-{freshness,references,index,consult}.md`;
  `scaffold/managed/themis/rules/builtin/GR-toth-*.yaml`;
  `scaffold/managed/themis/README.md`;
  `scaffold/managed/dot-claude/skills/toth/{SKILL.md,templates/flow.md,templates/module.md}`;
  `scaffold/managed/dot-claude/commands/gauntlet-{specify,plan,tasks}.md`;
  `scaffold/managed/dot-claude/skills/{task-loop,architecture-review}/SKILL.md`.
- Docs: `docs/ENGINE.md`, `docs/architecture.md`,
  `themis/rules/GR-import-layers.yaml`.
- This repo's refreshed copies (via `gauntlet init`) and its own `toth/`.
- Tests: new `tests/test_toth.py`, `tests/test_toth_rules.py`,
  `tests/test_repo_sync.py`; updates to `test_init_claude.py`,
  `test_scaffolding.py`, `test_refine_plan.py`.

## Risks

- **The repository check breaks existing tests or offline work.** Tests
  run phase commands in temporary repositories with no upstream, which
  the check skips with a warning; a test asserts that. Offline, `fetch`
  fails and the check is skipped, never blocking. `--skip-sync-check`
  covers a deliberate exception.
- **`git fetch` makes phase commands slow or prompts for credentials.**
  Run it with `GIT_TERMINAL_PROMPT=0` and a timeout, so a remote that
  wants a password or hangs becomes "skipped", never a hang.
- **Freshness warns on every change to a covered file**, including ones
  that do not change the flow. That is why it is soft: the warning is a
  prompt to look; committing the map with a refreshed `verified_at`
  clears it. A project can turn it `off` or `hard` in `[gates]`.
- **Textual symbol checks give false passes** (the word appears in a
  comment, or another function has the same name). Accepted: the check
  catches renames and deletions, which is its purpose, and the spec rules
  out checking the prose's correctness.
- **A template's placeholders end up in a spec.** If the flow template
  held the clarification marker, a spec or plan quoting it would be
  blocked by `refine` and the `clarifications-resolved` gate. Templates
  use `<...>` placeholders and HTML comments only, and a test enforces it.
- **The new plan section blocks features already planned.** It only
  affects plans generated after this change; existing `plan.md` files are
  never rewritten.
