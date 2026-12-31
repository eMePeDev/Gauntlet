# Guardrail: Conventional commit messages

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Commit messages should follow Conventional Commits (`type: summary`), e.g.
`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`,
`perf:`, `build:`, `ci:`.

## Rationale

Consistent commit history makes changelog generation and review easier.

## Enforcement

`gauntlet verdict` checks it (kind `commit_message_pattern`) and prints
`WARN`: `soft`, so it blocks nothing. It reads the latest existing commit,
so at pre-commit it judges the previous message, not the one being made.
