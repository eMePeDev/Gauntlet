# Guardrail: The Toth index lists every flow

**Status:** Applies globally, the same way for every project using this harness, once it has a `toth/` folder.

## Guardrail

`toth/README.md`'s index block lists every module folder and every flow
document, exactly as `gauntlet toth index` writes it. After adding,
renaming or removing a flow document, run `gauntlet toth index` and
commit the result with it. Never edit the block by hand.

## Rationale

The index is how an agent finds what is already mapped before it maps
something twice or plans without reading a map that exists.

## Enforcement

Evaluated by `gauntlet verdict` (kind `toth_index`, default `soft`): it
fails when `toth/README.md` or its markers are missing, or when the block
differs from what `gauntlet toth index` would write. Override per id
under `[gates]` in `themis.toml`.
