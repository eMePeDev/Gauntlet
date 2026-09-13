---
description: Refresh Atlas's knowledge entries for configured workspaces.
---
Run `atlas run`. For every module it reports as `written`, open that entry's `atlas/<workspace>/<module>/entry.md`, read the module's source at the workspace path in its front matter (and the diff since the last `analyzed_commit`, if this is a refresh rather than a first pass), and replace the body with real documentation, diagrams, and flow/feature maps. Diagrams go in Mermaid syntax, kept clean and focused on the functionality's flow (request -> use case/interactor -> entities/boundaries -> response, following clean architecture) rather than arbitrary code-structure diagrams. Modules reported `skipped-branch` or `skipped-no-registry` need no action here.
