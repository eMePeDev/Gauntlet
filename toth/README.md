# Gauntlet — Toth

<!--
Toth is this project's knowledge base of mapped flows, named after the
Egyptian god of writing and knowledge. It is the source of truth for how
the code behaves, as docs/architecture.md is for how it is structured.
`gauntlet init` writes this file once and never overwrites it.
-->

Before changing existing code, read the flows it belongs to here; if a
flow is not mapped yet, map it first (the `toth` skill). When a change
alters a flow's behaviour, its document changes in the same commit.

## Layout

```
toth/
  README.md          this file: the index below
  glossary.md        domain terms
  <module>/
    README.md        the module's overview
    <flow>.md        one mapped process or flow
```

`<module>` and `<flow>` are lowercase words joined by `-`. A flow that
spans several modules lives under the module of its entry point; the
other modules' READMEs link to it.

## Adding a flow

1. Map it with the `toth` skill, from the flow template it ships.
2. Run `gauntlet toth index` to refresh the index below.
3. Run `gauntlet verdict --stage precommit`: the `GR-toth-*` rules check
   the document's references and the index.

## Index

Written by `gauntlet toth index`; never edit between the markers by hand.

<!-- toth:index:start -->
- [cli](cli/README.md)
  - [Time estimate of a feature](cli/estimate.md)
  - [Issue sync after a phase command](cli/issue-sync.md)
  - [Phase transitions, specify to done](cli/phase-transitions.md)
  - [Verdict, every gate and rule against a change](cli/verdict.md)
- [github](github/README.md)
- [issues](issues/README.md)
<!-- toth:index:end -->
