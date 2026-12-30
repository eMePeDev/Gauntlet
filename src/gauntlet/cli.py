"""Gauntlet — the spec-driven-development engine's CLI.

Implemented natively per docs/ENGINE.md (never a runtime/package dependency
on Sanctum — see core/memory/constitution.md principle 9). Being built
incrementally per specs/engine/tasks.md; commands not yet implemented
simply aren't registered here yet.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from gauntlet.config import GauntletConfig
from gauntlet.estimates import Accuracy, Past, Similar, estimate_ranges, final_estimate, is_hit, midpoint, trend
from gauntlet.estimating import (
    Estimate,
    EstimateError,
    load_history,
    run_backfill,
    run_estimate,
    run_similar,
    run_tags,
    write_actual,
)
from gauntlet.flows import TothError, run_toth_find, run_toth_index
from gauntlet.github import GhClient, GhError, GithubConfigError, default_repo, parse_ref, validate_repo
from gauntlet.layout import SPECS_DIR
from gauntlet.issues import block_content, reconcile, render_block
from gauntlet.phases import (
    ApprovalError,
    check_repo_up_to_date,
    run_approve,
    run_done,
    run_implement,
    run_plan,
    run_reapprove,
    run_refine,
    run_specify,
    run_specify_from_issue,
    run_tasks,
)
from gauntlet.scaffolding import apply_scaffold
from gauntlet.state import FeatureState, ProjectState
from gauntlet.verdict import format_human, format_json, run_verdict, verdict_passed

app = typer.Typer(
    help="Gauntlet — spec-driven-development engine with hard-enforced guardrails.",
    no_args_is_help=True,
)

_PATH_OPTION = typer.Option(".", "--path", help="Project root.")

toth_app = typer.Typer(help="The Toth knowledge base: mapped flows under toth/.", no_args_is_help=True)
app.add_typer(toth_app, name="toth")


def _root(path: str) -> Path:
    return Path(path).resolve()


def _warn(message: str) -> None:
    typer.echo(f"warning: {message}", err=True)


_SKIP_SYNC_OPTION = typer.Option(
    False, "--skip-sync-check", help="Do not check that the branch is up to date with its upstream."
)


def _require_up_to_date(root: Path, skip: bool) -> None:
    """Refuse to start work while the branch is behind its upstream; warn when it cannot tell."""
    if skip:
        _warn("repository up-to-date check skipped (--skip-sync-check)")
        return
    sync = check_repo_up_to_date(root)
    if sync.status == "skipped":
        _warn(f"repository up-to-date check skipped: {sync.reason}")
    elif sync.status == "behind":
        typer.echo(
            f"{sync.branch} is {sync.behind} commit(s) behind {sync.upstream}: update it first "
            f"(e.g. `git pull`), or pass --skip-sync-check."
        )
        raise typer.Exit(code=1)


def _issue_title(feature_id: str, description: str) -> str:
    first_line = description.strip().splitlines()[0].strip() if description.strip() else ""
    return f"{feature_id}: {first_line}" if first_line else feature_id


def _sync_quietly(root: Path, feature_id: str, create_in: str | None = None,
                  create: bool = False, description: str = "") -> None:
    """Mirror a phase command's result on the feature's issue; never changes the exit code.

    A no-op with `[github] issues` off. On `specify` (`create=True`) an
    unlinked feature gets a new issue in `create_in` or `[github] repo`.
    Any failure becomes one warning.
    """
    config = GauntletConfig.load(root)
    if not config.github_issues:
        if create_in:
            _warn("[github] issues is off in themis.toml, so --repo was ignored and no issue was created.")
        return
    state = ProjectState.load(root)
    feature = state.features.get(feature_id)
    if feature is None:
        return
    client = GhClient(root)
    if feature.issue is None:
        if not create:
            return
        try:
            target = validate_repo(create_in, "--repo") if create_in else default_repo(config.github_repo)
        except GithubConfigError as exc:
            _warn(f"no issue was created for '{feature_id}': {exc}")
            return
        if target is None:
            _warn(
                f"no issue was created for '{feature_id}': no target repository — "
                "pass --repo <owner>/<name> or set [github] repo in themis.toml."
            )
            return
        try:
            body = render_block(block_content(root, feature))
            feature.issue = client.create_issue(target, _issue_title(feature_id, description), body)
        except Exception as exc:  # never let the mirror break the lifecycle
            _warn(
                f"no issue was created for '{feature_id}' in {target} ({exc}); open one and run "
                f"`gauntlet link {feature_id} {target}#<n>` to connect it."
            )
            return
        state.save()
        typer.echo(f"Created {feature.issue}")
    elif create_in and create_in != feature.issue.repo:
        _warn(f"'{feature_id}' is already linked to {feature.issue}; --repo {create_in} was ignored.")
    try:
        result = reconcile(client, root, feature)
    except Exception as exc:  # never let the mirror break the lifecycle
        _warn(f"{feature.issue} was not updated ({exc}); run `gauntlet sync {feature_id}` to catch up.")
        return
    for line in result.writes:
        typer.echo(line)
    for line in result.warnings:
        _warn(line)


@app.command()
def version() -> None:
    """Report the installed version."""
    typer.echo("gauntlet 0.1.0")


@app.command()
def init(
    path: str = _PATH_OPTION,
    name: str = typer.Option(None, "--name", help="Project name (default: the root folder's name)."),
    force: bool = typer.Option(
        False, "--force", help="Replace pre-commit/pre-push hooks that Gauntlet did not write."
    ),
    no_deps: bool = typer.Option(
        False, "--no-deps", help="Declare the Claude Code plugins but install neither them nor their runtimes."
    ),
) -> None:
    """Set up this project for Gauntlet from the scaffold shipped with this release."""
    root = _root(path)
    root.mkdir(parents=True, exist_ok=True)
    report = apply_scaffold(root, name or root.name, force=force, deps=not no_deps)
    typer.echo(report.format())
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def specify(
    feature_id: str = typer.Argument(..., help="Feature identifier, e.g. 'checkout'."),
    description: str = typer.Argument("", help="Short feature description."),
    repo: str = typer.Option(None, "--repo", help="Repository for the feature's issue, '<owner>/<name>'."),
    from_issue: str = typer.Option(
        None, "--from-issue", help="Start the spec from an existing issue: '<owner>/<name>#<n>', '#<n>' or '<n>'."
    ),
    path: str = _PATH_OPTION,
) -> None:
    """Create or update a feature spec."""
    root = _root(path)
    if from_issue is not None:
        if description or repo:
            _fail("--from-issue takes neither a description nor --repo: both come from the issue.")
        _specify_from_issue(root, feature_id, from_issue)
        return
    out = run_specify(root, feature_id, description)
    typer.echo(f"Wrote {out}")
    _sync_quietly(root, feature_id, create_in=repo, create=True, description=description)


def _specify_from_issue(root: Path, feature_id: str, ref_text: str) -> None:
    config = GauntletConfig.load(root)
    try:
        ref = parse_ref(ref_text, config.github_repo)
    except GithubConfigError as exc:
        _fail(str(exc))
    spec_path = root / SPECS_DIR / feature_id / "spec.md"
    if spec_path.exists():
        _fail(f"{SPECS_DIR}/{feature_id}/spec.md already exists — importing never overwrites a spec.")
    owner = ProjectState.load(root).feature_for_issue(ref)
    if owner is not None:
        _fail(f"{ref} is already linked to feature '{owner}'.")
    try:
        issue = GhClient(root).view_issue(ref)  # an explicit read: allowed with the opt-in off
    except GhError as exc:
        _fail(f"Cannot read {ref}: {exc}")
    out = run_specify_from_issue(root, feature_id, ref, issue.get("title") or "", issue.get("body") or "")
    typer.echo(f"Wrote {out} from {ref} and linked '{feature_id}' to it.")
    if not config.github_issues:
        typer.echo("[github] issues is off in themis.toml, so nothing was written to GitHub.")
        return
    _sync_quietly(root, feature_id)


@app.command()
def refine(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
) -> None:
    """Check a spec for unresolved [NEEDS CLARIFICATION] markers."""
    remaining, spec_path = run_refine(_root(path), feature_id)
    if remaining:
        typer.echo(f"{spec_path} still has unresolved markers:")
        for line in remaining:
            typer.echo(f"  {line}")
        raise typer.Exit(code=1)
    typer.echo(f"{spec_path} is clean — no [NEEDS CLARIFICATION] markers remain.")
    _sync_quietly(_root(path), feature_id)


def _approval_via() -> str:
    return "terminal" if _in_terminal() else "non-interactive"


def _in_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _confirm_approval(root: Path, what: str) -> None:
    """With `[approvals] require_terminal`, stop unless a person in a terminal says yes. Runs before any write."""
    if not GauntletConfig.load(root).approvals_require_terminal:
        return
    if not _in_terminal():
        _fail(
            "Approvals need an interactive terminal here ([approvals] require_terminal in themis.toml): "
            "the user has to run this command."
        )
    if not typer.confirm(f"Approve {what}?"):
        _fail("Not approved.")


def _approve(root: Path, feature_id: str, phase: str) -> None:
    try:
        run_approve(root, feature_id, phase, _approval_via())
    except ApprovalError as exc:
        _fail(str(exc))


@app.command()
def refined(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
    skip_sync_check: bool = _SKIP_SYNC_OPTION,
) -> None:
    """Approve a clean spec and generate the plan."""
    root = _root(path)
    _confirm_approval(root, f"the spec of '{feature_id}'")
    _require_up_to_date(root, skip_sync_check)
    remaining, spec_path = run_refine(root, feature_id)
    if remaining:
        typer.echo(f"{spec_path} still has unresolved markers:")
        for line in remaining:
            typer.echo(f"  {line}")
        raise typer.Exit(code=1)
    _approve(root, feature_id, "refined")
    out = run_plan(root, feature_id)
    typer.echo(f"Approved 'refined'. Wrote {out}")
    _sync_quietly(root, feature_id)


@app.command()
def plan(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
    skip_sync_check: bool = _SKIP_SYNC_OPTION,
) -> None:
    """(Re)generate the implementation plan."""
    root = _root(path)
    _require_up_to_date(root, skip_sync_check)
    ok, reason = ProjectState.load(root).can_start(feature_id, "planned")
    if not ok:
        typer.echo(reason)
        raise typer.Exit(code=1)
    out = run_plan(root, feature_id)
    typer.echo(f"Wrote {out}")
    _sync_quietly(root, feature_id)


@app.command()
def planned(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
) -> None:
    """Approve the plan and generate the task breakdown."""
    root = _root(path)
    _confirm_approval(root, f"the plan of '{feature_id}'")
    state = ProjectState.load(root)
    feature = state.features.get(feature_id, FeatureState(feature_id=feature_id))
    if "planned" not in feature.artifacts:
        typer.echo(f"No plan recorded for '{feature_id}' — run `gauntlet plan {feature_id}` first.")
        raise typer.Exit(code=1)
    _approve(root, feature_id, "planned")
    out = run_tasks(root, feature_id)
    typer.echo(f"Approved 'planned'. Wrote {out}")
    _sync_quietly(root, feature_id)


@app.command()
def tasks(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
) -> None:
    """(Re)generate the task breakdown."""
    root = _root(path)
    ok, reason = ProjectState.load(root).can_start(feature_id, "tasks")
    if not ok:
        typer.echo(reason)
        raise typer.Exit(code=1)
    out = run_tasks(root, feature_id)
    typer.echo(f"Wrote {out}")
    _sync_quietly(root, feature_id)


@app.command()
def approve(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
    skip_sync_check: bool = _SKIP_SYNC_OPTION,
) -> None:
    """Approve the task breakdown and enter the implement phase."""
    root = _root(path)
    _confirm_approval(root, f"the tasks of '{feature_id}'")
    _require_up_to_date(root, skip_sync_check)
    state = ProjectState.load(root)
    feature = state.features.get(feature_id, FeatureState(feature_id=feature_id))
    if "tasks" not in feature.artifacts:
        typer.echo(f"No tasks recorded for '{feature_id}' — run `gauntlet tasks {feature_id}` first.")
        raise typer.Exit(code=1)
    _approve(root, feature_id, "tasks")
    run_implement(root, feature_id)
    typer.echo(f"Approved 'tasks'. '{feature_id}' is now in the implement phase.")
    _sync_quietly(root, feature_id)


@app.command()
def reapprove(
    feature_id: str = typer.Argument(...),
    document: str = typer.Argument(..., help="spec, plan or tasks."),
    path: str = _PATH_OPTION,
) -> None:
    """Approve a changed document again; the feature stays in its phase."""
    root = _root(path)
    _confirm_approval(root, f"the current {document} of '{feature_id}'")
    try:
        approved = run_reapprove(root, feature_id, document, _approval_via())
    except ApprovalError as exc:
        _fail(str(exc))
    typer.echo(f"Approved the current text of {approved}.")
    _sync_quietly(root, feature_id)


@app.command()
def implement(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
    skip_sync_check: bool = _SKIP_SYNC_OPTION,
) -> None:
    """Mark a feature as entering the implement phase."""
    root = _root(path)
    _require_up_to_date(root, skip_sync_check)
    ok, reason = ProjectState.load(root).can_start(feature_id, "implement")
    if not ok:
        typer.echo(reason)
        raise typer.Exit(code=1)
    run_implement(root, feature_id)
    typer.echo(f"'{feature_id}' is now in the implement phase.")
    _sync_quietly(root, feature_id)


@app.command()
def done(
    feature_id: str = typer.Argument(...),
    path: str = _PATH_OPTION,
) -> None:
    """Finish a feature: every task checked and the ci verdict passing."""
    root = _root(path)
    problems = run_done(root, feature_id)
    if problems:
        typer.echo("\n".join(problems))
        raise typer.Exit(code=1)
    typer.echo(f"'{feature_id}' is done.")
    _record_actual_quietly(root, feature_id)
    _sync_quietly(root, feature_id)


def _print_actual(feature_id: str, actual: dict) -> None:
    ratios = "".join(f"; ×{value:g} of the {phase} estimate" for phase, value in actual.get("ratio", {}).items())
    typer.echo(f"'{feature_id}' took {_hours(actual['lead_time_hours'])} (from {actual['source']}{ratios})")


def _record_actual_quietly(root: Path, feature_id: str) -> None:
    """Write what the feature took and ask for its key points; never changes `done`'s exit code."""
    try:
        _print_actual(feature_id, write_actual(root, feature_id))
    except Exception as exc:  # the feature is done whether or not it could be measured
        _warn(f"what '{feature_id}' took was not recorded ({exc}); run `gauntlet estimate --actual {feature_id}`.")
        return
    typer.echo(f"Write its key points in {SPECS_DIR}/{feature_id}/estimate.md (the `estimate` skill), for the next estimates.")


def _fail(message: str) -> None:
    typer.echo(message, err=True)
    raise typer.Exit(code=1)


def _hours(value: float) -> str:
    return f"{value:g}h"


def _print_similar(similar: list[Similar]) -> None:
    for item in similar:
        typer.echo(f"  {item.feature_id}: similarity {item.score:.2f}, took {_hours(item.hours)}")


def _print_report(history: list[Past]) -> None:
    if not history:
        typer.echo("No finished feature has its actual time recorded yet.")
        return
    for past in history:
        block = final_estimate(past.doc)
        if block is None:
            verdict = "no estimate"
        else:
            ranges = [
                f"{phase} {_hours(low)}–{_hours(high)}"
                for phase, (low, high) in estimate_ranges(past.doc).items()
            ]
            place = "inside" if is_hit(block, past.hours) else "outside"
            verdict = f"{', '.join(ranges)}; {place}, ×{past.hours / midpoint(block):.2f}"
        typer.echo(f"{past.feature_id}: took {_hours(past.hours)} ({verdict})")
    compared = trend(history)
    if compared is None:
        typer.echo("Trend: not enough history (six features with an estimate and an actual are needed).")
        return

    def line(label: str, group: Accuracy) -> str:
        return f"{label} {group.count}: median error {group.median_error:g}%, inside the range {group.hit_rate:g}%"

    typer.echo(line("Trend: last", compared[0]) + "; " + line("previous", compared[1]))


def _print_estimate(feature_id: str, result: Estimate) -> None:
    low, high = result.lead_time_hours
    basis = result.basis if isinstance(result.basis, str) else ", ".join(result.basis)
    typer.echo(
        f"'{feature_id}' at {result.phase}: lead time {_hours(low)}–{_hours(high)} "
        f"(basis: {basis}; calibration ×{result.calibration:g})"
    )
    _print_similar(result.similar)


@app.command()
def estimate(
    feature_id: str = typer.Argument(None, help="Feature to estimate, from the tags and size in its estimate.md."),
    tags: bool = typer.Option(False, "--tags", help="List the tags in use, to reuse before inventing one."),
    similar: str = typer.Option(None, "--similar", help="List the finished features closest to this one."),
    actual: str = typer.Option(None, "--actual", help="Write what this done feature took (`done` does it by itself)."),
    report: bool = typer.Option(False, "--report", help="Compare every finished feature's estimate with what it took."),
    backfill: bool = typer.Option(False, "--backfill", help="Write what earlier done features took, from git."),
    path: str = _PATH_OPTION,
) -> None:
    """Estimate a feature's lead time and write it to its estimate.md, or query past estimates."""
    root = _root(path)
    if sum((feature_id is not None, tags, similar is not None, actual is not None, report, backfill)) != 1:
        _fail(
            "Give exactly one of <feature-id>, --tags, --similar <feature-id>, --actual <feature-id>, "
            "--report or --backfill."
        )
    warnings: list[str] = []
    try:
        if tags:
            in_use, warnings = run_tags(root)
            for dimension, counts in in_use.items():
                typer.echo(f"{dimension}: " + (", ".join(f"{tag} ({n})" for tag, n in counts) or "none yet"))
        elif similar is not None:
            matches, warnings = run_similar(root, similar)
            _print_similar(matches)
            if not matches:
                typer.echo(f"No finished feature shares a tag with '{similar}'.")
        elif actual is not None:
            _print_actual(actual, write_actual(root, actual))
        elif report:
            history, warnings = load_history(root)
            _print_report(history)
        elif backfill:
            written, warnings = run_backfill(root)
            for done_id, block in written:
                _print_actual(done_id, block)
            if not written:
                typer.echo("No done feature is missing its actual time.")
        else:
            result = run_estimate(root, feature_id)
            warnings = result.warnings
            _print_estimate(feature_id, result)
    except EstimateError as exc:
        _fail(str(exc))
    for warning in warnings:
        _warn(warning)


@app.command()
def link(
    feature_id: str = typer.Argument(...),
    ref: str = typer.Argument(..., help="'<owner>/<name>#<n>', or '#<n>'/'<n>' with [github] repo."),
    path: str = _PATH_OPTION,
) -> None:
    """Link an existing GitHub issue to an existing feature."""
    root = _root(path)
    config = GauntletConfig.load(root)
    state = ProjectState.load(root)
    feature = state.features.get(feature_id)
    if feature is None:
        _fail(f"No feature '{feature_id}' — run `gauntlet specify {feature_id}` first.")
    try:
        issue_ref = parse_ref(ref, config.github_repo)
    except GithubConfigError as exc:
        _fail(str(exc))
    client = GhClient(root)
    try:
        client.view_issue(issue_ref)  # an explicit read: allowed with the opt-in off
    except GhError as exc:
        _fail(f"Cannot read {issue_ref}: {exc}")
    owner = state.feature_for_issue(issue_ref)
    if owner is not None and owner != feature_id:
        _fail(f"{issue_ref} is already linked to feature '{owner}'.")
    feature.issue = issue_ref
    state.save()
    typer.echo(f"Linked '{feature_id}' to {issue_ref}.")
    if not config.github_issues:
        typer.echo("[github] issues is off in themis.toml, so nothing was written to GitHub.")
        return
    try:
        result = reconcile(client, root, feature)
        for line in result.writes:
            typer.echo(line)
        for line in result.warnings:
            typer.echo(f"warning: {line}", err=True)
    except GhError as exc:
        typer.echo(
            f"warning: {issue_ref} was not updated ({exc}); "
            f"run `gauntlet sync {feature_id}` to catch up.",
            err=True,
        )


@app.command()
def sync(
    feature_id: str = typer.Argument(None, help="Feature to sync (default: every linked feature)."),
    path: str = _PATH_OPTION,
) -> None:
    """Bring linked GitHub issues in line with the repository."""
    root = _root(path)
    config = GauntletConfig.load(root)
    if not config.github_issues:
        _fail("[github] issues is off in themis.toml — set `issues = true` under [github] to sync.")
    state = ProjectState.load(root)
    if feature_id is not None:
        feature = state.features.get(feature_id)
        if feature is None or feature.issue is None:
            _fail(f"'{feature_id}' is not linked to an issue — run `gauntlet link {feature_id} <ref>`.")
        features = [feature]
    else:
        features = [f for f in state.features.values() if f.issue is not None]
        if not features:
            typer.echo("No feature is linked to an issue.")
            return
    client = GhClient(root)
    failed = False
    for feature in features:
        try:
            result = reconcile(client, root, feature)
        except GhError as exc:
            typer.echo(f"error: '{feature.feature_id}' ({feature.issue}): {exc}", err=True)
            failed = True
            continue
        for line in result.warnings:
            typer.echo(f"warning: {line}", err=True)
        for line in result.writes:
            typer.echo(line)
        if not result.writes:
            typer.echo(f"{feature.issue}: up to date")
    if failed:
        raise typer.Exit(code=1)


@app.command()
def verdict(
    stage: str = typer.Option("ci", "--stage", help="precommit, prepush, or ci."),
    as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
    path: str = _PATH_OPTION,
) -> None:
    """Run every guardrail gate and rule pack against the project."""
    root = _root(path)
    results = run_verdict(root, stage)
    typer.echo(format_json(results) if as_json else format_human(results))
    if not verdict_passed(results):
        raise typer.Exit(code=1)


@toth_app.command("find")
def toth_find(
    paths: list[str] = typer.Argument(..., help="Files to look up, relative to the project root."),
    as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
    path: str = _PATH_OPTION,
) -> None:
    """List the mapped flows whose `covers` match any of the given files."""
    root = _root(path)
    try:
        matches, warnings = run_toth_find(root, paths)
    except TothError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1)
    for warning in warnings:
        _warn(warning)
    if as_json:
        typer.echo(json.dumps([{"path": m.path, "title": m.title, "matched": m.matched} for m in matches], indent=2))
        return
    if not matches:
        typer.echo(f"no mapped flow covers {' '.join(paths)}")
        return
    for match in matches:
        typer.echo(f"{match.path} — {match.title} — covers {', '.join(match.matched)}")


@toth_app.command("index")
def toth_index(path: str = _PATH_OPTION) -> None:
    """Rewrite the index block of toth/README.md from the flow documents."""
    root = _root(path)
    try:
        readme, changed = run_toth_index(root)
    except TothError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1)
    rel = readme.relative_to(root).as_posix()
    typer.echo(f"Updated {rel}" if changed else f"{rel} index is up to date")


if __name__ == "__main__":
    app()
