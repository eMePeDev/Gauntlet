# Guardrail: One commit per functionality/flow

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

A commit should correspond to one coherent functionality or flow, not a
bundle of unrelated work staged together because it happened to land in
the same session. Before committing, check what's staged: if it spans
more than one independent piece of work (e.g. a guardrail-system change,
an unrelated doc handoff, and a new feature's spec, all at once), split
it into separate commits — one per functionality/flow — instead of
committing everything in one shot. Each commit's message should be able
to stand on its own as a description of *one* thing that changed and why.

**During a feature's `implement` phase**, `tasks.md`'s own MVP-sized
tasks (see `GR-mvp-sized-tasks`) are the concrete unit this guardrail
maps to: a finished, checked-off task is a natural commit boundary — one
commit per completed task, not one commit for several tasks bundled
together, and not a task split across multiple commits either.

## Rationale

Git history is read by people (and agents) who weren't there when the
work happened — a commit log is the storytelling medium for "what
happened and why," not just a backup mechanism. A commit that mixes
several unrelated flows into one blob forces every future reader to
untangle which lines belong to which change, breaks `git bisect` and
`git blame` as useful tools (a regression in flow A can't be isolated
from unrelated flow B's changes in the same commit), and makes code
review and changelog generation much harder. Coherent, single-flow
commits keep the history legible as a sequence of understandable steps,
each independently revertable and independently explainable.

This guardrail was written after a session staged everything from an
entire working block — guardrail-tagging changes, a project rename, three
unrelated Sanctum handoff docs, and a new feature's spec/plan/tasks — as
one `git add -A` before ever attempting a commit, which would have
produced exactly the kind of unreadable, multi-flow commit this guardrail
exists to prevent.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it when:

- a commit's diff clearly spans multiple unrelated functionalities/flows
  that could each stand as their own commit, or
- `git add -A` (or similar) is used to stage everything accumulated
  across a long or varied session without first reviewing whether it
  should be split, or
- a commit message tries to describe several unrelated things at once
  (a strong signal the commit itself should have been split first).
