# Tasks: engine

Generated from `specs/engine/plan.md`. Check off tasks as you implement
them — `gauntlet verdict` will check these boxes against your diff once
task E lands (until then, no automated check runs against this file).

Each task is an independently demonstrable vertical slice: after any one
of them lands, the repo works and something real just became usable that
wasn't before. Per `GR-commit-per-flow`, each task gets its own commit —
commit A once it's done and demonstrated, before starting B, and so on;
never bundle two tasks into one commit or split one task across several.

- [x] **A — `specify` works end-to-end.** Add `src/gauntlet/layout.py`
      (`CORE_DIR`, `SPECS_DIR`, `GUARDRAILS_DIR`), `state.py`
      (`ProjectState`/`FeatureState`/`ArtifactState` dataclasses,
      `load`/`save`/`record_artifact` only — `approve`/`can_start` land in
      task B), `templates.py` (`render_spec`, `write_artifact`),
      `phases.py` (`run_specify`), and wire `gauntlet specify <feature-id>
      <description>` into `cli.py`.
      **DoD:** `gauntlet specify demo "a demo feature" --path <tmp>`
      writes `specs/demo/spec.md` matching Sanctum's `spec.md.j2` shape
      (Summary filled in, the other four sections carrying
      `NEEDS-CLARIFICATION`), and `core/state.json` records a `specify`
      artifact for `demo`. A test exercises this against a temp directory.

- [x] **B — `refine`/`refined`/`plan`/`planned` work end-to-end, with
      phase-order enforcement.** Extend `state.py` with `approve`,
      `is_approved`, `previous_phase`, `can_start` (returns `(ok,
      reason)`, `PHASE_ORDER = ["specify", "refined", "planned", "tasks",
      "implement"]`). Add `render_plan` to `templates.py`; `run_refine`,
      `run_plan` to `phases.py`. Wire `gauntlet refine`, `refined`,
      `plan`, `planned` into `cli.py`, each calling `can_start` before
      starting a phase and refusing with the reason if not ok.
      **DoD:** on a temp dir seeded by task A's `specify`: `refine` on a
      spec still carrying its placeholder markers exits 1 and lists them;
      after resolving the markers by hand, `refine` exits 0 and `refined`
      approves + writes `plan.md`; attempting `plan` before `refined` is
      approved is refused with a message naming `gauntlet refined
      <feature-id>`. A test covers the blocked and unblocked paths.

- [ ] **C — `tasks`/`approve`/`implement` complete the lifecycle.** Add
      `render_tasks` to `templates.py`; `run_tasks`, `run_implement` to
      `phases.py`. Wire `gauntlet tasks`, `approve`, `implement` into
      `cli.py` (`approve` = approve 'tasks' then call `run_implement`,
      matching Sanctum's combined command).
      **DoD:** continuing the task A/B temp dir, running `tasks` then
      `approve` writes `tasks.md` and leaves `core/state.json` showing
      the feature's phase as `implement`; `implement` on a feature that
      was never specified is refused. A test covers the full specify ->
      refine -> refined -> plan -> planned -> tasks -> approve chain on
      one temp dir, asserting every artifact file and state transition.

- [ ] **D — rule pack loading.** Add `src/gauntlet/rules.py`
      (`RuleDefinition` dataclass with `applies_to: dict | None = None`;
      `load_rule_packs(root)` reading `themis/rules/builtin/*.yaml` then
      `themis/rules/*.yaml`, later id wins). Add `pyyaml>=6.0` to
      `pyproject.toml` dependencies.
      **DoD:** `load_rule_packs(<this repo's root>)` returns all 9
      built-in `GR-*` rules actually present in
      `themis/rules/builtin/*.yaml` today, each `RuleDefinition` round-
      tripping its yaml's fields including `applies_to`. A second test,
      on a temp dir with a `themis/rules/GR-adr-required.yaml` carrying a
      different `default_strictness`, confirms the project-local file
      wins over a same-id builtin.

- [ ] **E — `verdict` works, unconditionally, and the installed git hooks
      stop failing.** Add `src/gauntlet/config.py` (`GauntletConfig`:
      `gate_overrides`, `test_coverage_threshold`; `load`/`save` against
      `themis.toml` via `tomllib`/`tomli_w`), `gates.py`
      (`changed_files`/`diff_text`/`is_source_file` plus the 5 built-in
      gate functions, each with its own internal relevance check per
      `plan.md` step 7), `verdict.py` (`GateResult`, `run_verdict`,
      `verdict_passed`, `format_human`, `format_json`). Wire `gauntlet
      verdict --stage {precommit,prepush,ci} [--json]` into `cli.py`. Add
      `tomli-w>=1.0` to `pyproject.toml` dependencies.
      **DoD:** tests cover all 5 built-in gates twice each — once where
      they pass trivially (nothing relevant in the diff) and once where
      they actually block or would flag something — plus a rule-pack
      case from `themis/rules/`. Then, in this repo: run
      `gauntlet specify engine ...` / `refine` / `refined` / `plan` /
      `planned` / `tasks` / `approve` for real, using the tool on its own
      feature (see plan.md's Risks: `gate_phase_order` will otherwise
      block this very commit, since it's a non-doc source change with no
      approved feature). Once `engine` has an approved `tasks` phase,
      `git commit` this task's changes for real — the `pre-commit` hook
      installed by `scripts/install.sh` runs `gauntlet verdict --stage
      precommit` and it now exists and passes. That successful commit
      *is* this task's end-to-end demonstration.
