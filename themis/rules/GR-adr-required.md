# Guardrail: ADR required for architecture-sensitive changes

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Changes to architecture-sensitive paths (core logic, guardrail/verdict-style
modules) should include an ADR under `docs/adr/`.

## Rationale

Architecture decisions need a documented trail so future changes don't
blindly break assumptions that were never written down.

## Enforcement

`gauntlet verdict` checks it (kind `path_requires_companion`) and prints
`WARN`: `soft`, so it blocks nothing. It sees only the paths the rule
lists; flag any other architecture-relevant change without an ADR.
