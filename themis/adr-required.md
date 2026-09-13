# Guardrail: ADR required for architecture-sensitive changes

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Changes to architecture-sensitive paths (core logic, guardrail/verdict-style
modules) should include an ADR under `docs/adr/`.

## Rationale

Architecture decisions need a documented trail so future changes don't
blindly break assumptions that were never written down.

## Enforcement

Soft instruction only — no automated check runs this. Flag it when a
relevant change lands without a corresponding ADR.
