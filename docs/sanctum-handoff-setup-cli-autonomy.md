# Handoff to Sanctum: `.claude/commands/setup-cli.md` should tell the agent to keep going

## What happened

While implementing the engine per `docs/ENGINE.md`, an agent hit the
installed `pre-commit` hook failing because `gauntlet verdict` didn't exist
yet. `.claude/commands/setup-cli.md` already said (correctly) that this is
expected and that the fix is to implement the contract in `docs/ENGINE.md`
natively — but it stopped short of telling the agent to *proceed* with that
implementation on its own. The agent paused and asked the user for
permission multiple times before starting real work, even though the file
already contained everything needed to justify continuing unprompted.

The agent initially "fixed" this by editing `.claude/commands/setup-cli.md`
directly to add an explicit "proceed without asking" instruction. That edit
was reverted — `.claude/commands/*.md` is generated/refreshed by
`scripts/install.sh`/`install.ps1` (see this repo's own
`docs/sanctum-handoff-install-script.md` for the same ownership boundary
applied to the installer itself), so a local edit here would be silently
discarded the next time `/setup-cli` runs, and the fix belongs in whatever
Sanctum source generates this wrapper's content, not in the generated file
itself.

## What needs to happen

In whatever Sanctum source produces `.claude/commands/setup-cli.md`'s body,
add a closing instruction along these lines, after the existing paragraph
that points at `docs/ENGINE.md`:

> Once this script has run, proceed straight into that implementation work
> without stopping to ask whether you should — this file having told you to
> is the authorization. Follow `specs/engine/tasks.md` (or generate it via
> `specs/engine/plan.md` if it doesn't exist yet) task by task, one commit
> per task per `GR-commit-per-flow`. If the installed `pre-commit`/
> `pre-push` hooks fail because `gauntlet verdict` doesn't exist yet, that
> failure itself is the signal to keep implementing per `docs/ENGINE.md`
> until it passes for real — never reach for `git commit --no-verify` or
> otherwise weaken/skip the hook to get past it. Only stop and ask the user
> when `docs/ENGINE.md` and `specs/engine/*.md` genuinely don't cover the
> situation you've hit.

This mirrors a pattern already established for guardrail docs in this
harness (create-only prose vs. always-refreshed generated content): any
instruction meant to survive a re-run of `/setup-cli` has to originate in
Sanctum's generator, not be patched into the generated `.claude/commands/`
output directly.
