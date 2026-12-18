# __PROJECT_NAME__ Architecture

<!--
This file is the project's architecture contract. Code follows it;
changing the architecture means changing this document first, with the
user's approval. `gauntlet init` writes it once and never overwrites it.

Fill in each section below. Keep it short: an agent reads it before
planning and before closing every task. A project without layers can say
so under Style and leave the Layers table empty.
-->

## Style

<!--
Name the style and what it means here in one or two sentences, e.g.
"Clean Architecture: business rules know nothing about frameworks,
databases or the UI", "hexagonal (ports and adapters)", "MVVM per
feature", or "no layering: a small script project".
-->

## Layers

<!--
One row per layer, innermost first. "Paths" are fnmatch globs relative to
the repository root (`*` also matches `/`). "May depend on" lists the
layers this one is allowed to import; every other layer is forbidden.

Example:

| Layer | Paths | May depend on |
|---|---|---|
| domain | `src/app/domain/*` | — |
| application | `src/app/application/*` | domain |
| infrastructure | `src/app/infra/*` | domain, application |
| interface | `src/app/api/*` | application, domain |
-->

| Layer | Paths | May depend on |
|---|---|---|

## Dependency rule

<!--
State the rule in one sentence, e.g. "Dependencies point inward: an inner
layer never imports an outer one."

To have `gauntlet verdict` enforce the table, add a project guardrail
`themis/rules/GR-<id>.yaml` of kind `import_boundaries` (the
`add-guardrail` skill writes it), mapping each row:

    params:
      layers:            # Layer -> its Paths
        domain: ["src/app/domain/*"]
        application: ["src/app/application/*"]
        infrastructure: ["src/app/infra/*"]
      forbidden:         # Layer -> the layers NOT in "May depend on"
        domain: [application, infrastructure]
        application: [infrastructure]
      python_roots: ["src"]        # Python: folders holding top-level packages
      # jvm_roots: ["src/main/kotlin"]   Java/Kotlin source folders
      # aliases: {"@/": "src/"}          JS/TS import aliases

It checks only lines a change adds; see docs/ENGINE.md for how imports
are recognised in Python, JavaScript/TypeScript and Java/Kotlin.
-->

## Where things go

<!--
Where new code of each kind belongs, so two people put the same thing in
the same place, e.g.:
- entities and business rules: `src/app/domain/`
- use cases: `src/app/application/`
- database, HTTP clients, file access: `src/app/infra/`
- shared helpers: say where, and that duplicating one is a defect.
-->

## Exceptions

<!--
Each accepted deviation from the rule above: what, where, why, and who
approved it (date). An exception not listed here is a defect.
-->
