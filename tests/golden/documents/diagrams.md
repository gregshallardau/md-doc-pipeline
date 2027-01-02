---
title: Golden Diagrams
---
# Golden Diagrams

## Flowchart

```mermaid
flowchart LR
    A[Draft] --> B{Approved?}
    B -->|yes| C([Publish])
    B -.->|no| D[(Archive)]
    subgraph Review
        B
    end
```

## Sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request
    S-->>C: Response
```

## State

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review : submit
    Review --> Approved : approve
    Approved --> [*]
```

## Gantt

```mermaid
gantt
    title Launch plan
    dateFormat YYYY-MM-DD
    section Design
    Research   :done, a1, 2026-01-05, 14d
    Wireframes :active, after a1, 10d
    section Build
    Backend    :b1, 2026-01-26, 30d
```

## Charts

```mermaid
pie title Revenue by region
    "North" : 42
    "South" : 23
    "East" : 18
```

```mermaid
donut showData
    "Done" : 64
    "In progress" : 24
    "Blocked" : 12
```

```mermaid
xychart-beta
    title "Quarterly revenue"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Revenue ($K)"
    bar [120, 145, 160, 190]
    line [110, 140, 150, 170]
```

```mermaid
gauge
    title Customer satisfaction
    value: 72
    max: 100
```
