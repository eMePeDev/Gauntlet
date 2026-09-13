"""Gauntlet — placeholder CLI.

This is a stub: enough for `uv tool install` to succeed and for the
`gauntlet` binary to exist, so Sanctum's install.sh has something real to
install. The actual engine (specify/refine/plan/tasks/implement/verdict/
hub/atlas/mimir — currently living under Sanctum's own src/sanctum/, which
is out of Sanctum's scope per its Install+Settlement-only concept) still
needs to be extracted here.
"""

from __future__ import annotations

import typer

app = typer.Typer(
    help="Gauntlet — spec-driven-development engine with hard-enforced guardrails (placeholder).",
    no_args_is_help=True,
)


@app.command()
def version() -> None:
    """Report that this is a placeholder build."""
    typer.echo("gauntlet 0.1.0 (placeholder — engine not yet extracted from Sanctum)")


if __name__ == "__main__":
    app()
