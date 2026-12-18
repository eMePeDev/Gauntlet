---
module: <module>
flow: <flow>
covers:
  - "<glob of a file whose change can change this flow>"
verified_at: <commit sha this map was checked against>
tests:
  - "<path of a test that exercises this flow>"
---
# Flow: <title>

## Purpose

<What this flow does and why it exists, in two or three sentences.>

## Entry point

<Who starts it and how: a command, a request, an event, a schedule;
`<path/to/file.ext>::<symbol>`.>

## Steps

1. <What happens first> — `<path/to/file.ext>::<symbol>`
2. <What happens next> — `<path/to/file.ext>::<symbol>`

## Diagram

```mermaid
sequenceDiagram
    participant Caller
    participant Module
    Caller->>Module: <call>
    Module-->>Caller: <result>
```

## State and data

| Reads / writes | What | Where |
|---|---|---|
| <reads or writes> | <the data> | <file, table, field, variable> |

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| <filesystem / network / database / process / external-service / state> | <what changes outside the flow> | <yes, how / no> |

## Invariants

- <What must stay true for callers and data.>

## Pitfalls

- <A known trap or past bug> — fixed in `<commit>`.

## Unknowns

- <What reading the code did not confirm.>
