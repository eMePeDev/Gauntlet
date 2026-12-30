# Progress: gates-that-bite

Handoff record for the `implement` phase. Read this before starting work
on `gates-that-bite`; newest entry first.

## 2026-12-30 — task A done

**Done**
- A gate or evaluator may return `None`: nothing was checked. The report
  prints `[GUIDE]`, the JSON has `evaluated: false`, and it never blocks.
- `handoff_log_required` is evaluated: checking a task off without that
  feature's `progress.md` in the same change warns.
- ENGINE.md, the verdict map, two skills and the guardrail prose follow.

**DoD shown**
- Full suite: 423 tests. This repository's verdict prints 9 `[GUIDE]`.

**Broken, skipped or pending**
- The handoff check reads `tasks.md` only, not the `task-*.md` files of
  features split into modules.

**Current state**
- Tasks B–F are open. Nothing pushed.

**Next**
- Task B: the project's own checks.
