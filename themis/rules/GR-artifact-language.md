# Guardrail: Artifacts in English, conversation in the user's language

**Status:** Applies to this project, in every phase and to every agent.

## Guardrail

Everything produced as part of a feature's lifecycle is written in
**English**: `spec.md`, `plan.md`, `tasks.md`, `progress.md`, `cost.md`,
guardrails (`themis/rules/GR-*.yaml`/`.md`), `docs/`, commit messages,
code, code comments and test names, and whatever `gauntlet sync` publishes
to a linked GitHub issue. This holds even when the request that started
the work was written in another language: translate its intent into the
artifact, never paste it untranslated. A spec started with `gauntlet
specify --from-issue` quotes the issue verbatim under `## Source issue`;
that quote stays as written, but every section around it is English.

Every conversational reply to the user in chat — answers, progress
summaries, questions, explanations of what a command did — is written in
the **user's language**: Portuguese (pt-BR) for this project's maintainer.
Keep identifiers, file paths, commands and quoted output as they are
inside that prose. Check the language of each reply before sending it,
especially after long stretches of English tool output or file writing,
and when resuming from an English summary of earlier work.

## Rationale

Specs, plans and tasks are mainly read and acted on by AI agents, and the
rest of the toolchain (`docs/ENGINE.md`, templates, guardrails, gate
messages) is English: keeping every artifact in one language makes them
easier to search, match against templates and reuse across sessions. The
maintainer, however, works in Portuguese, and a reply in another language
costs them effort and attention. During the 2026-12-16 session the agent
drifted into English replies for a long stretch; the maintainer asked on
2026-12-18 that both halves of this rule always hold.

## Enforcement

Soft instruction only — no automated check runs this (`gauntlet verdict`
reports it as `GUIDE` with "no automated checker"). Flag it when:

- a lifecycle artifact, commit message or synced issue text is written in
  a language other than English, or
- a chat reply to the user is not in the user's language.
