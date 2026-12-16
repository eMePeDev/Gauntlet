"""Gauntlet — the spec-driven-development engine's CLI.

Implemented natively per docs/ENGINE.md (never a runtime/package dependency
on Sanctum — see core/memory/constitution.md principle 9). Being built
incrementally per specs/engine/tasks.md; commands not yet implemented
simply aren't registered here yet.
"""

from __future__ import annotations

from pathlib import Path

import typer

from gauntlet.phases import run_specify

app = typer.Typer(
    help="Gauntlet — spec-driven-development engine with hard-enforced guardrails.",
    no_args_is_help=True,
)

_PATH_OPTION = typer.Option(".", "--path", help="Project root.")


def _root(path: str) -> Path:
    return Path(path).resolve()


@app.command()
def version() -> None:
    """Report the installed version."""
    typer.echo("gauntlet 0.1.0")


@app.command()
def specify(
    feature_id: str = typer.Argument(..., help="Feature identifier, e.g. 'checkout'."),
    description: str = typer.Argument("", help="Short feature description."),
    path: str = _PATH_OPTION,
) -> None:
    """Create or update a feature spec."""
    out = run_specify(_root(path), feature_id, description)
    typer.echo(f"Wrote {out}")


if __name__ == "__main__":
    app()
