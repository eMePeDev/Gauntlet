# Tasks: agent-skills

Generated from `specs/agent-skills/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Each task ships one skill as a managed scaffold file, refreshes this
repository's copy with `gauntlet init` in the same commit (the drift test
must pass), and is its own commit. No engine code under `src/gauntlet/*.py`
changes. From task B on, the work itself follows the `task-loop` skill
shipped in A.

- [x] **A — `task-loop` skill and the skill tests.** Write
      `scaffold/managed/dot-claude/skills/task-loop/SKILL.md` in the
      shared shape (front matter `name`/`description` EN+PT/
      `user-invocable: true`; *When to use*, *Steps*, *Never*, *Done
      when*) with the ten steps of plan §2. Add
      `tests/test_scaffold_skills.py` (for every scaffold skill: YAML front
      matter parses, `name` equals the folder, `description` non-empty, no
      `GR-[a-z0-9]` anywhere in the file; the new skills declare
      `user-invocable: true`) and grow the expected set in
      `tests/test_init_claude.py`. Scaffold `gauntlet-implement` wrapper:
      follow `task-loop` for each task. ENGINE.md `init` section: list the
      skills `init` ships. Run `gauntlet init` here.
      **DoD:** suite passes; the skill test fails when a `GR-` id is
      planted in a temp copy of a skill (probe, then revert);
      `gauntlet init` in a temp project installs `.claude/skills/task-loop/`;
      `git status` clean after `init` here.
- [ ] **B — `verdict-triage` skill.** The per-gate table of plan §3
      (`phase-order`, `clarifications-resolved`, `task-diff-sync`,
      `constitution-compliance`, `secret-scan`, rule-pack results), the
      re-run of `gauntlet verdict --stage precommit`, the rule that a gate
      is relaxed only by the user as a dated `themis.toml` override with
      its removal condition, and "if this disagrees with
      `docs/ENGINE.md`, ENGINE.md wins". Checked against
      `src/gauntlet/gates.py` for every gate's trigger and message.
      **DoD:** in a throwaway clone, reproduce a `constitution-compliance`
      block (source change, no test) and a `clarifications-resolved`
      block; following only the skill's steps unblocks both without
      `--no-verify`; the skill names every gate id `gates.py` emits.
- [ ] **C — `add-guardrail` skill.** Steps of plan §4: gather the fields,
      refuse a missing `GR-` prefix or an existing id, validate
      `applies_to` against the constitution's "Guardrail scoping" list
      read at run time, pick an evaluated `kind`
      (`commit_message_pattern`, `path_requires_companion`,
      `diff_size_limit`, with their `params`) or a guidance-only kind and
      say which, write `themis/rules/GR-<id>.yaml` + `.md` (Status /
      Guardrail / Rationale / Enforcement), confirm with `gauntlet
      verdict`. Scaffold `themis/README.md` "Adding a new guardrail"
      points to the skill; `docs/backlog/add-guardrail-command.md` notes
      the skill covers the need until a command exists.
      **DoD:** in a temp project set up by `gauntlet init`, following the
      skill creates a `path_requires_companion` guardrail that the verdict
      loads and that blocks a commit missing the companion, and the
      commit with the companion passes.
- [ ] **D — `public-push-check` skill and wrap-up.** Read-only steps of
      plan §5 (visibility via `gh repo view`, what would be published,
      scan of added lines for home paths / e-mail addresses outside
      reserved example domains and `noreply` / private IPs / local
      hostnames, new author identities vs. the remote's history,
      file:line report, stop for the user; credentials left to
      `secret-scan`). `AGENTS.md`: `task-loop` in "How to do the work",
      `public-push-check` before any push. `uv build`: the wheel contains
      the four new `SKILL.md` files.
      **DoD:** run on this repository before this feature's push, with its
      report shown to the user; a planted local home path in a temp
      commit of a throwaway clone is reported with file and line.
