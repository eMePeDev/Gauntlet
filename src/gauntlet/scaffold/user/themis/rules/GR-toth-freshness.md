# Guardrail: Mapped flows change with their code

**Status:** Applies globally, the same way for every project using this harness, once it has a `toth/` folder.

## Guardrail

A `toth/<module>/<flow>.md` document is the source of truth for how its
flow behaves. When a commit changes a file the document's `covers` globs
match, the same commit updates the document: its steps, state, side
effects, invariants or diagram when the behaviour changed, and in any
case its `verified_at` once the map has been checked against the new
code. A change that does not alter the flow still refreshes
`verified_at`, which records that someone looked.

## Rationale

A map that silently falls behind its code is worse than no map: the next
agent trusts it and plans from behaviour that no longer exists. The
moment the covered code changes is the only moment the change's author
knows exactly what moved.

## Enforcement

Evaluated by `gauntlet verdict` (kind `toth_freshness`, default
`soft`): it warns when a changed path matches a flow document's `covers`
and that document is not among the changed paths, naming both. Make it
blocking with `GR-toth-freshness = "hard"` under `[gates]` in
`themis.toml`, or turn it off with `"off"`.
