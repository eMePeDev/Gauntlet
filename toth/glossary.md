# Gauntlet — Glossary

<!--
Domain terms used across toth/ flow documents, specs and code: one entry
per term, so every document means the same thing by it. Add a term the
first time a flow document needs it. `gauntlet init` writes this file once
and never overwrites it.

Format:

**<term>** — what it means in this project, in one or two sentences.
Where it lives in the code, when it has one place (`path::symbol`).
-->

**feature** — one unit of work that goes through the lifecycle
(`specify` → `done`), identified by a short slug; its documents live in
`specs/<feature-id>/` and its state in `core/state.json`.

**phase** — where a feature is in the lifecycle: `specify`, `refined`,
`planned`, `tasks`, `implement`, `done`; mirrored on its issue as the
`phase:<phase>` label.

**Gauntlet block** — the part of a linked issue's body between the
whole-line `<!-- gauntlet:start -->` and `<!-- gauntlet:end -->` markers,
owned and rewritten by Gauntlet; text outside it belongs to people.

**reconcile** — reading a linked issue once and sending only the writes
that make it match the repository (`src/gauntlet/issues.py::reconcile`).

**linked feature** — a feature whose state records an `issue`
(`<owner>/<name>#<n>`), set by `specify` with issue sync on, or by
`gauntlet link`.

