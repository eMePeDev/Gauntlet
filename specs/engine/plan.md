# Implementation Plan: engine

**Depends on:** `specs/engine/spec.md` (refined and approved)

## Approach

Build the engine as a set of small, independent modules under
`src/gauntlet/`, mirroring Sanctum's module boundaries (so anyone who
knows Sanctum's layout can find their way around) but with independent
code and a couple of deliberate simplifications (no Jinja2, no Pydantic —
see Resolved Decisions in `spec.md`). Wire it into `cli.py` last, replacing
the placeholder `version` command with the real subcommand surface (kept
alongside, not removed — it's still useful as a smoke-test command).

1. **Layout constants** (`src/gauntlet/layout.py`). Just the four
   directory name constants (`CORE_DIR = "core"`, `SPECS_DIR = "specs"`,
   `GUARDRAILS_DIR = "themis"`) — no `CARTOGRAPHY_DIR` needed yet, nothing
   in scope touches `atlas/`.

2. **Phase state machine** (`src/gauntlet/state.py`). `ProjectState`,
   `FeatureState`, `ArtifactState` as dataclasses (no Pydantic — this is
   plain data, hashing + JSON round-trip, no validation complex enough to
   need a schema library). `PHASE_ORDER = ["specify", "refined",
   "planned", "tasks", "implement"]`. `load`/`save` against
   `core/state.json`. `record_artifact`, `approve`, `is_approved`,
   `can_start` (returns `(ok, reason)`, reason naming the exact command
   to run first) — same behavior as Sanctum's, single-project only (no
   `modules`/hub fields).

3. **Config** (`src/gauntlet/config.py`). `GauntletConfig` dataclass,
   matching `docs/ENGINE.md`'s `themis.toml` schema in full for
   round-trip fidelity: `project_name: str = "unnamed-project"`,
   `mode: str = "standalone"`, `require_approval: list[str] =
   ["specify", "refined", "planned", "tasks"]`, `gate_overrides:
   dict[str, str]` (rule/gate id -> "hard"|"soft"|"off"),
   `assistants_enabled: list[str] = ["claude-code"]`,
   `test_coverage_threshold: float = 80.0`. `load`/`save` against
   `themis.toml` using stdlib `tomllib` (read) and `tomli_w` (write, new
   dependency — small, single-purpose, already a Sanctum dependency too).
   Missing file behaves as all-defaults, exactly like Sanctum's
   `ThemisConfig.load`. Only `gate_overrides` (via `strictness_for`) and
   `test_coverage_threshold` are actually read elsewhere in this feature;
   the rest round-trips unused (`mode` is always treated as standalone —
   hub mode itself is out of scope, per `spec.md`).

4. **Templates** (`src/gauntlet/templates.py`). Three plain Python
   functions — `render_spec(feature_id, description)`,
   `render_plan(feature_id)`, `render_tasks(feature_id)` — returning the
   same Markdown shape as Sanctum's `spec.md.j2`/`plan.md.j2`/
   `tasks.md.j2` (verified against the read templates in
   `.../Sanctum/src/sanctum/templates/`), just as f-strings instead of
   rendered Jinja templates. A `write_artifact(path, content)` helper
   (`mkdir -p` the parent, write text) shared by all three phases.

5. **Phases** (`src/gauntlet/phases.py`, one file — each function is
   5-15 lines, doesn't warrant Sanctum's one-file-per-phase split at this
   size): `run_specify`, `run_refine` (returns remaining markers + path),
   `run_plan`, `run_tasks`, `run_implement` — same responsibilities as
   Sanctum's `phases/*.py`, minus every hub/`modules` branch.

6. **Rule pack schema + loader** (`src/gauntlet/rules.py`).
   `RuleDefinition` dataclass: `id`, `description`, `kind`,
   `default_strictness: str = "soft"`, `applies_to: dict | None = None`,
   `params: dict = {}`. `load_rule_packs(root)`: read every
   `themis/rules/builtin/*.yaml` then every `themis/rules/*.yaml`
   directly (non-recursive — per `docs/ENGINE.md`, subdirectories like
   `rules/builtin/` itself are not re-descended into on this second
   pass) (`pyyaml`, new dependency), later id wins so a project override
   replaces a builtin with the same id — matches
   `themis/README.md`'s documented override mechanism.

7. **Verdict gates** (`src/gauntlet/gates.py`). `changed_files(root, mode)`
   / `diff_text(root, mode)` via `git diff --cached` (mode="staged") or
   `git diff @{u}...HEAD` falling back to `HEAD~1..HEAD` then `HEAD`
   (mode="range") — same fallback chain as Sanctum's `_RANGE_CANDIDATES`.
   `is_source_file(path)`: excludes `core/` and `.git/`, and
   `.md`/`.toml`/`.lock`/`.json`/`.yaml`/`.yml` files, same allowlist
   logic as Sanctum's. The 5 built-in gate functions
   (`gate_phase_order`, `gate_clarifications_resolved`,
   `gate_task_diff_sync`, `gate_constitution_compliance`,
   `gate_secret_scan`), each `(root, state, mode) -> (passed: bool,
   message: str)`, ported from Sanctum's `verdict/gates.py` line for
   line in logic (only the `hub`/`module_name`/`specs_root` parameters
   dropped — standalone-only, `specs_root` is always `root`): the first
   4 each check `is_source_file`-filtered `changed_files` internally and
   pass trivially when nothing relevant changed; `clarifications-resolved`
   and `secret-scan` run unconditionally, exactly as Sanctum has them.

8. **Verdict engine + report** (`src/gauntlet/verdict.py`).
   `GateResult` dataclass (`id`, `passed`, `strictness`, `message`,
   `blocking` property). `run_verdict(root, stage) -> list[GateResult]`:
   resolve `mode` from `stage` (`"staged"` for `precommit`, `"range"`
   otherwise), then run all 5 built-in gates unconditionally — no
   up-front filter; each gate's own internal logic (from step 7) decides
   whether it has anything to flag — plus every loaded rule pack
   (dispatched by `kind` through the same three evaluator functions
   Sanctum has:
   `commit_message_pattern`, `path_requires_companion`,
   `diff_size_limit`), each wrapped with `strictness_for(id, default)`
   from `GauntletConfig`. `verdict_passed(results) -> bool`. `format_human`
   / `format_json`, matching Sanctum's output shape (`[PASS/BLOCK/WARN]
   (strictness) id: message`, then a `Verdict: PASS`/`FAIL` summary
   line) so existing muscle memory / any future tooling that parses this
   output transfers.

9. **CLI wiring** (`src/gauntlet/cli.py`). Add the 9 commands listed in
   `spec.md`'s Functional Requirements to the existing `typer.Typer()`
   app, each a thin wrapper: resolve `root = Path(path).resolve()`, call
   the phase/verdict function, `typer.secho`/`typer.echo` the result,
   `raise typer.Exit(code=1)` on failure — same error-surfacing pattern
   Sanctum's `cli.py` uses. Keep the existing `version` command as-is.

10. **Tests** (`tests/`, new — none exist yet). Cover: the full
    specify -> refine -> refined -> plan -> planned -> tasks -> approve ->
    implement happy path on a temp dir (each phase's file gets written,
    state transitions correctly, out-of-order phase attempts are
    refused); `refine` reporting vs. approving with remaining markers;
    each of the 5 built-in gates in isolation, both its trivial-pass case
    (nothing relevant changed) and its blocking case; a project-authored
    `themis/rules/<id>.yaml` overriding a builtin of the same id;
    `themis.toml` round-trip.

## Affected areas

- `src/gauntlet/layout.py`, `state.py`, `config.py`, `templates.py`,
  `phases.py`, `rules.py`, `gates.py`, `verdict.py` — all new.
- `src/gauntlet/cli.py` — add the 9 commands; `version` untouched.
- `pyproject.toml` — add `pyyaml>=6.0` and `tomli-w>=1.0` to
  `dependencies` (both already proven-stable choices, since Sanctum
  depends on the same two for the same purposes).
- `tests/` — new directory, one test module per area above.
- Nothing under `themis/`, `core/`, `scripts/`, or `.claude/` changes —
  this feature only makes the CLI those already reference actually work.

## Risks

- **Verdict runs, and blocks, on every commit from day one.** Once task E
  lands and the already-installed git hooks call a `gauntlet verdict`
  that actually exists, `gate_phase_order` will block the very next
  commit that changes non-doc source without an approved feature —
  including, potentially, this feature's own remaining tasks (C/D/E) if
  `specs/engine/tasks.md` isn't approved via `gauntlet approve` by then.
  Validate task E's own commit against the real hook, not just against
  tests, so this is caught before it surprises the next person to commit.
- **No tests exist for the harness's core product yet.** This feature is
  the first real test suite in the repo; get the temp-dir fixture pattern
  right here since everything after this feature will build on it.
- **`themis.toml` doesn't exist in this repo yet.** First real read will
  hit the "missing file -> defaults" path — needs to be exercised by a
  test, not just assumed to work.
- **Contract drift from Sanctum over time.** Because this is an
  independent reimplementation (not a dependency), a future Sanctum
  change to gate behavior, template shape, or phase names won't
  automatically reach Gauntlet. Acceptable per the explicit "implement
  natively" choice, but worth a periodic manual diff against Sanctum's
  `verdict/`, `phases/`, and `templates/` if Sanctum evolves.
