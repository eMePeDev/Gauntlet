# Handoff to Sanctum: guardrail `.md` docs moved to `themis/rules/`

## What changed

The 9 built-in guardrail prose docs used to sit at the root of `themis/`
(`themis/GR-adr-required.md`, etc.). They've been moved to `themis/rules/`,
alongside `themis/rules/builtin/` (the synced `.yaml` definitions):

- Old: `themis/GR-<id>.md`
- New: `themis/rules/GR-<id>.md`

## Why

A project-authored guardrail (created via the future `add-guardrail`
command — see `docs/sanctum-feature-request-add-guardrail-command.md`)
pairs `themis/rules/GR-<id>.yaml` with `themis/rules/GR-<id>.md`, both
living directly under `rules/`, one level up from `rules/builtin/` (which
is reserved for Sanctum-synced built-ins). Having the built-in guardrails'
`.md` docs sit at the root of `themis/` instead — one level higher than
where a project's own guardrails live — was an inconsistent location: two
kinds of the same artifact (a guardrail's prose doc) that should read the
same way ended up in different places depending only on whether the
guardrail was built-in or project-authored. Moving the built-ins' `.md`
docs into `rules/` alongside where project-authored ones already belong
makes both consistent, and keeps everything a project might want to
`grep`/list as "this project's guardrails" under one directory.

## What needs to happen in `install.sh` / `install.ps1`

The 9 create-only blocks currently write to `themis/GR-<id>.md` — e.g.:

```sh
if [ ! -f themis/GR-adr-required.md ]; then
  cat > themis/GR-adr-required.md <<'GUARDRAIL_EOF'
...
```

These need to target `themis/rules/GR-<id>.md` instead (creating
`themis/rules/` first if it doesn't exist — `themis/rules/builtin/` is
already created earlier in the script, so `mkdir -p themis/rules` needs to
run before or instead of that). Do this for all 9: `GR-adr-required`,
`GR-commit-format`, `GR-large-diff-warning`, `GR-mvp-sized-tasks`,
`GR-no-quality-drift`, `GR-ownership-boundary`, `GR-sensor-verified-done`,
`GR-session-handoff`, `GR-verify-before-done`.

The `themis/README.md` template embedded in the installer also needs
updating to match — its current text (as of the last sync) still says
"Write the paired `GR-<name>.md` at the root of `themis/`"; it should say
`rules/GR-<name>.md` instead. This repo's own `themis/README.md` has
already been hand-updated to the new wording as a stopgap — it'll be
overwritten back to whatever the installer's template says on the next
`setup-cli` run, so the fix needs to land in the generator's template
itself to stick.

## Why this belongs to Sanctum, not Gauntlet

Same reasoning as the prior handoffs in this directory: `install.sh` /
`install.ps1` and the `themis/README.md` they generate are Sanctum-owned
deliverables (per `GR-ownership-boundary`), rebuilt from this project's
guardrail content on each Sanctum-side sync rather than hand-edited here.
The location convention only actually takes effect once the generator
itself points at the new paths.
