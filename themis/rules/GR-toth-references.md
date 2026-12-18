# Guardrail: Flow documents point at code that exists

**Status:** Applies globally, the same way for every project using this harness, once it has a `toth/` folder.

## Guardrail

Every `` `path::symbol` `` reference in a `toth/` flow document names a
file that exists and a symbol that still occurs in it; every `covers`
glob matches at least one file; every `tests` path exists; and the front
matter is readable and agrees with the document's location. When code is
renamed, moved or deleted, the maps that cite it are fixed in the same
change.

## Rationale

References are the part of a map a machine can check. A rename or a
deletion that breaks one is a sure sign the map no longer describes the
code, and catching it costs nothing.

## Enforcement

Evaluated by `gauntlet verdict` (kind `toth_references`, default
`soft`) over every flow document at every stage, listing each broken
reference, glob or path. The symbol check is textual (the name occurs as
a whole word in the file), so it catches renames and deletions but not a
description that became wrong. Override per id under `[gates]` in
`themis.toml`.
