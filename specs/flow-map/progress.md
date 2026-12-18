# Progress: flow-map

Handoff record for the `flow-map` feature (`GR-session-handoff`). Newest
entry first.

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
