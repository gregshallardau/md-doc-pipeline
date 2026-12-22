---
title: Mermaid flowchart and graph stress test
---

# Mermaid flowchart and graph stress test

Flowcharts first (directions, shapes, edges, labels, subgraphs, loops, size and page-flow), then the other
node-and-edge diagrams: state, ER, sequence, class. Each heading says what the case checks. Quote the
case ID (for example **F23**) when giving feedback.


# 1. Flowchart basics

## F1 · Top-down, linear

```mermaid
flowchart TD
    A[Start] --> B[Step one] --> C[Step two] --> D[End]
```

## F2 · Left-right, linear

```mermaid
flowchart LR
    A[Start] --> B[Step one] --> C[Step two] --> D[End]
```

## F3 · Bottom-up

```mermaid
flowchart BT
    A[Start] --> B[Step one] --> C[End]
```

## F4 · Right-left

```mermaid
flowchart RL
    A[Start] --> B[Step one] --> C[End]
```

## F5 · `graph` keyword, TB

```mermaid
graph TB
    A --> B
    A --> C
    B --> D
    C --> D
```

## F6 · Decision with two branches that rejoin

```mermaid
flowchart TD
    A[Request] --> B{Valid?}
    B -->|Yes| C[Process]
    B -->|No| D[Reject]
    C --> E[Done]
    D --> E
```

## F7 · Decision with three branches

```mermaid
flowchart TD
    A[Order] --> B{Status}
    B -->|New| C[Create]
    B -->|Paid| D[Ship]
    B -->|Cancelled| E[Refund]
    C --> F[Notify]
    D --> F
    E --> F
```

## F8 · Single node

```mermaid
flowchart TD
    A[Only node]
```

## F9 · Two disconnected chains

```mermaid
flowchart LR
    A --> B --> C
    X --> Y --> Z
```

# 2. Node shapes

## F10 · All classic shapes

```mermaid
flowchart LR
    a[Rectangle] --> b(Rounded) --> c([Stadium]) --> d[[Subroutine]]
    d --> e[(Database)] --> f((Circle)) --> g{Diamond} --> h{{Hexagon}}
    h --> i[/Parallelogram/] --> j[\Alt parallelogram\] --> k[/Trapezoid\] --> l[\Inverse trapezoid/]
    l --> m(((Double circle))) --> n>Flag]
```

## F11 · Same shapes, top-down

```mermaid
flowchart TD
    a[Rectangle] --> b(Rounded) --> c([Stadium]) --> d[[Subroutine]]
    d --> e[(Database)] --> f((Circle)) --> g{Diamond} --> h{{Hexagon}}
```

## F12 · New `@{ shape }` syntax

```mermaid
flowchart LR
    a@{ shape: rect, label: "Process" } --> b@{ shape: diamond, label: "Decision" }
    b --> c@{ shape: cyl, label: "Store" }
    b --> d@{ shape: doc, label: "Document" }
    b --> e@{ shape: hex, label: "Prepare" }
```

# 3. Edges and labels

## F13 · Every edge style

```mermaid
flowchart LR
    A --> B
    A --- C
    A -.-> D
    A ==> E
    A --o F
    A --x G
    A <--> H
    A -.- I
    A === J
```

## F14 · Edge labels, all styles

```mermaid
flowchart LR
    A -->|solid| B
    A -.->|dotted| C
    A ==>|thick| D
    A ---|no arrow| E
    A -- text in line --> F
    A -. dotted text .-> G
```

## F15 · Long edge labels

```mermaid
flowchart TD
    A[Source] -->|This is a rather long edge label that might wrap or collide| B[Target]
    A -->|Another long label describing a different transition between steps| C[Other]
    B --> D[End]
    C --> D
```

## F16 · Chained edges and `&` fan-out/fan-in

```mermaid
flowchart LR
    A --> B & C & D
    B & C & D --> E
    E --> F
```

## F17 · Many edges between the same two nodes

```mermaid
flowchart LR
    A -->|first| B
    A -->|second| B
    A -->|third| B
    B -->|back| A
```

## F18 · Self loop

```mermaid
flowchart TD
    A[Retry] -->|again| A
    A --> B[Done]
```

## F19 · Back edge (a loop)

```mermaid
flowchart TD
    A[Start] --> B[Work]
    B --> C{Good enough?}
    C -->|No| B
    C -->|Yes| D[Ship]
```

## F20 · Several nested loops

```mermaid
flowchart TD
    A --> B --> C --> D --> E
    E -->|retry C| C
    D -->|retry B| B
    E -->|restart| A
```

## F21 · Crossing edges

```mermaid
flowchart TD
    A --> D
    A --> E
    B --> D
    B --> F
    C --> E
    C --> F
    A --> F
    C --> D
```

## F22 · Edge length hints (extra dashes)

```mermaid
flowchart TD
    A --> B
    A ----> C
    A ------> D
    B --> E
    C --> E
    D --> E
```

# 4. Labels and text

## F23 · Long node labels

```mermaid
flowchart TD
    A[Customer submits an application through the online portal with all supporting documents] --> B[Automated pre-screening checks identity, credit history and eligibility criteria]
    B --> C[Case is routed to the appropriate regional underwriting team for manual review]
```

## F24 · Explicit line breaks

```mermaid
flowchart LR
    A["First line<br/>Second line<br/>Third line"] --> B["Bold <b>text</b><br/><i>italic</i>"]
```

## F25 · Markdown strings

```mermaid
flowchart LR
    A["`**Bold** and *italic*`"] --> B["`Line one
    line two`"]
```

## F26 · Unicode, symbols, quotes

```mermaid
flowchart LR
    A["Café ✓"] --> B["R&D (2025)"] --> C["50% off — 'sale'"] --> D["日本語テキスト"] --> E["a < b > c"]
```

## F27 · Very short labels

```mermaid
flowchart LR
    A[1] --> B[2] --> C[3] --> D[A] --> E[B]
```

## F28 · Labels of very different widths

```mermaid
flowchart TD
    A[x] --> B[A medium length label]
    A --> C[A very very very very very long label that goes on and on]
    A --> D[y]
```

## F29 · Quoted labels with brackets and punctuation

```mermaid
flowchart LR
    A["Step (1): load [data]"] --> B["Step {2}: transform"] --> C["Step 3; save, then exit"]
```

# 5. Subgraphs

## F30 · One subgraph

```mermaid
flowchart TD
    subgraph Backend
        A[API] --> B[(DB)]
    end
    C[Client] --> A
```

## F31 · Two side-by-side subgraphs with a cross link

```mermaid
flowchart LR
    subgraph Frontend
        A[Web] --> B[Mobile]
    end
    subgraph Backend
        C[API] --> D[(DB)]
    end
    B --> C
```

## F32 · Nested subgraphs

```mermaid
flowchart TD
    subgraph Cloud
        subgraph Region1[Region 1]
            A[Service A] --> B[Service B]
        end
        subgraph Region2[Region 2]
            C[Service C] --> D[Service D]
        end
    end
    U[User] --> A
    B --> C
```

## F33 · Three levels deep

```mermaid
flowchart TD
    subgraph L1[Level 1]
        subgraph L2[Level 2]
            subgraph L3[Level 3]
                A --> B
            end
            C --> A
        end
        D --> C
    end
    E --> D
```

## F34 · Edges to and from a subgraph itself

```mermaid
flowchart TD
    subgraph One
        A --> B
    end
    subgraph Two
        C --> D
    end
    One --> Two
    X --> One
    Two --> Y
```

## F35 · Subgraph with its own direction

```mermaid
flowchart TD
    subgraph Row[Left to right inside]
        direction LR
        A --> B --> C
    end
    S[Start] --> A
    C --> E[End]
```

## F36 · Subgraph title much wider than content

```mermaid
flowchart TD
    subgraph S[This subgraph title is far wider than the single small node inside it]
        A[x]
    end
```

## F37 · Many small subgraphs

```mermaid
flowchart LR
    subgraph s1[One]
        a1 --> a2
    end
    subgraph s2[Two]
        b1 --> b2
    end
    subgraph s3[Three]
        c1 --> c2
    end
    subgraph s4[Four]
        d1 --> d2
    end
    a2 --> b1
    b2 --> c1
    c2 --> d1
```

## F38 · Empty subgraph

```mermaid
flowchart TD
    subgraph Empty
    end
    A --> B
```

# 6. Styling

## F39 · classDef and `:::`

```mermaid
flowchart LR
    A[Good]:::ok --> B[Warn]:::warn --> C[Bad]:::bad
    classDef ok fill:#d1fae5,stroke:#059669,color:#064e3b
    classDef warn fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef bad fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
```

## F40 · `style` and `linkStyle`

```mermaid
flowchart LR
    A --> B --> C
    style A fill:#2563eb,color:#fff,stroke:#1e3a8a,stroke-width:3px
    style B fill:#fff,stroke:#dc2626,stroke-dasharray: 5 5
    linkStyle 0 stroke:#dc2626,stroke-width:4px
    linkStyle 1 stroke:#16a34a,stroke-dasharray: 4
```

## F41 · Coloured subgraph

```mermaid
flowchart TD
    subgraph S[Highlighted]
        A --> B
    end
    style S fill:#eff6ff,stroke:#2563eb,stroke-width:2px
```

## F42 · Dark theme

```mermaid
%%{init: {"theme": "dark"}}%%
flowchart TD
    A[Start] --> B{Choice}
    B -->|Yes| C[One]
    B -->|No| D[Two]
    subgraph S[Group]
        C --> E
    end
```

## F43 · Title in frontmatter

```mermaid
---
title: A flowchart with a title
---
flowchart LR
    A --> B --> C
```

# 7. Size and page-flow

## F44 · Wide: 14 steps left to right (needs wrapping or shrinking)

```mermaid
flowchart LR
    n1[Step number 1] --> n2[Step number 2]
    n3[Step number 3] --> n4[Step number 4]
    n5[Step number 5] --> n6[Step number 6]
    n7[Step number 7] --> n8[Step number 8]
    n9[Step number 9] --> n10[Step number 10]
    n11[Step number 11] --> n12[Step number 12]
    n13[Step number 13] --> n14[Step number 14]
    n2 --> n3
    n4 --> n5
    n6 --> n7
    n8 --> n9
    n10 --> n11
    n12 --> n13
```

## F45 · Wide fan-out: one parent, 12 children

```mermaid
flowchart TD
    R[Root]
    R --> c1[Child 1]
    R --> c2[Child 2]
    R --> c3[Child 3]
    R --> c4[Child 4]
    R --> c5[Child 5]
    R --> c6[Child 6]
    R --> c7[Child 7]
    R --> c8[Child 8]
    R --> c9[Child 9]
    R --> c10[Child 10]
    R --> c11[Child 11]
    R --> c12[Child 12]
```

## F46 · Wide fan-out with long labels

```mermaid
flowchart TD
    R[Root]
    R --> c1[Child node with label 1]
    R --> c2[Child node with label 2]
    R --> c3[Child node with label 3]
    R --> c4[Child node with label 4]
    R --> c5[Child node with label 5]
    R --> c6[Child node with label 6]
    R --> c7[Child node with label 7]
    R --> c8[Child node with label 8]
```

## F47 · Tall: 25 steps top-down (page splitting)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
```

## F48 · Large mixed graph (about 30 nodes)

```mermaid
flowchart TD
    A[Intake] --> B{Type?}
    B -->|Retail| C[Retail queue]
    B -->|Corporate| D[Corporate queue]
    B -->|Partner| E[Partner queue]
    C --> F[Verify identity]
    D --> G[Verify entity]
    E --> H[Verify contract]
    F --> I{Pass?}
    G --> I
    H --> I
    I -->|No| J[Request more info]
    J --> K[Wait for customer]
    K -->|Replied| F
    K -->|Timeout| L[Close case]
    I -->|Yes| M[Risk scoring]
    M --> N{Score}
    N -->|Low| O[Auto approve]
    N -->|Medium| P[Analyst review]
    N -->|High| Q[Senior review]
    P --> R{Decision}
    Q --> R
    R -->|Approve| O
    R -->|Decline| S[Decline letter]
    O --> T[Provision]
    T --> U[Welcome pack]
    U --> V[Onboarding call]
    V --> W[Handover]
    S --> X[Archive]
    L --> X
    W --> X
```

## F49 · Large LR graph with subgraphs

```mermaid
flowchart LR
    subgraph Ingest
        a1[Sources] --> a2[Collector] --> a3[Queue]
    end
    subgraph Process
        b1[Validate] --> b2[Enrich] --> b3[Transform]
        b3 --> b4[Aggregate]
    end
    subgraph Serve
        c1[(Warehouse)] --> c2[API]
        c1 --> c3[Dashboards]
        c1 --> c4[Exports]
    end
    a3 --> b1
    b4 --> c1
    b1 -->|rejects| d1[Dead letter]
    d1 -.->|replay| a3
```

## F50 · Flowchart directly after text, then directly followed by text

A paragraph right before the diagram.

```mermaid
flowchart LR
    A --> B --> C
```

A paragraph right after the diagram.

## F51 · Two flowcharts back to back

```mermaid
flowchart LR
    A --> B
```

```mermaid
flowchart LR
    C --> D
```

## F52 · Flowchart in a list item

1. A step with a diagram:

   ```mermaid
   flowchart LR
       A --> B --> C
   ```

2. The next step.

## F53 · Flowchart in a blockquote

> A callout with a diagram.
>
> ```mermaid
> flowchart LR
>     A --> B
> ```


# 8. Edge cases that should fail gracefully

## F54 · Unknown line inside a flowchart (should warn and skip it)

```mermaid
flowchart TD
    A --> B
    this line is not valid mermaid
    B --> C
```

## F55 · Reserved word `end` as a label

```mermaid
flowchart TD
    A[start] --> B["end"]
```

## F56 · Duplicate node ids with different labels

```mermaid
flowchart TD
    A[First] --> B
    A[Second] --> C
```

## F57 · Node ids with digits and underscores

```mermaid
flowchart LR
    node_1[One] --> node_2[Two] --> n3[Three]
    n3 --> node_1
```

## F58 · Hexagon with a space in its label (used to abort the whole build)

```mermaid
flowchart LR
    A[Order] --> MQ{{Message queue}} --> B[Notify]
    MQ --> H{{Hex}}
```

# 9. State diagrams

## S1 · Baseline

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Running : start
    Running --> Idle : stop
    Running --> Failed : error
    Failed --> Idle : reset
    Failed --> [*]
```

## S2 · Composite state

```mermaid
stateDiagram-v2
    [*] --> Active
    state Active {
        [*] --> Working
        Working --> Paused : pause
        Paused --> Working : resume
    }
    Active --> [*] : quit
```

## S3 · Choice, fork and join

```mermaid
stateDiagram-v2
    state choice <<choice>>
    state fork <<fork>>
    state join <<join>>
    [*] --> choice
    choice --> fork : yes
    choice --> [*] : no
    fork --> A
    fork --> B
    A --> join
    B --> join
    join --> [*]
```

## S4 · Notes and long labels

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved : approved by the regional compliance team after review
    Pending --> Rejected : rejected for incomplete documentation
    note right of Pending : waiting for human action
    Approved --> [*]
```

## S5 · Left-right direction with many states

```mermaid
stateDiagram-v2
    direction LR
    [*] --> S1
    S1 --> S2
    S2 --> S3
    S3 --> S4
    S4 --> S5
    S5 --> S6
    S6 --> S7
    S7 --> [*]
```

## S6 · Self transitions

```mermaid
stateDiagram-v2
    [*] --> A
    A --> A : tick
    A --> B : done
    B --> B : wait
```

# 10. Entity-relationship

## E1 · Baseline

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    PRODUCT ||--o{ LINE_ITEM : "is in"
    CUSTOMER {
        int id PK
        string name
        string email
    }
    ORDER {
        int id PK
        int customer_id FK
        date placed_at
    }
```

## E2 · Every cardinality

```mermaid
erDiagram
    A ||--|| B : one-to-one
    A ||--o| C : one-to-zero-or-one
    A ||--o{ D : one-to-many
    A ||--|{ E : one-to-one-or-many
    A }o--o{ F : many-to-many
    A }|..|{ G : non-identifying
```

## E3 · Many entities (10) and a crowd of links

```mermaid
erDiagram
    USER ||--o{ POST : writes
    USER ||--o{ COMMENT : writes
    POST ||--o{ COMMENT : has
    POST }o--o{ TAG : tagged
    USER }o--o{ GROUP : member
    GROUP ||--o{ POST : owns
    POST ||--o{ MEDIA : embeds
    USER ||--o| PROFILE : has
    PROFILE ||--o{ LINK : lists
    COMMENT ||--o{ REACTION : receives
    USER ||--o{ REACTION : gives
```

## E4 · Entity with many attributes

```mermaid
erDiagram
    EMPLOYEE {
        int id PK
        string first_name
        string last_name
        string email UK
        string phone
        date hire_date
        decimal salary
        int manager_id FK
        int department_id FK
        string job_title
        boolean active
    }
    DEPARTMENT {
        int id PK
        string name
    }
    DEPARTMENT ||--o{ EMPLOYEE : employs
```

# 11. Sequence diagrams

## Q1 · Baseline

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    A->>B: Hello Bob
    B-->>A: Hi Alice
    A->>B: How are you?
    B-->>A: Great
```

## Q2 · Six participants, long messages

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web app
    participant G as API gateway
    participant S as Auth service
    participant D as Database
    participant M as Mail service
    U->>W: Submit the registration form with all required details
    W->>G: POST /register
    G->>S: Validate and create the account
    S->>D: INSERT user
    D-->>S: ok
    S->>M: Send the welcome email with the verification link
    S-->>G: 201 Created
    G-->>W: Account created
    W-->>U: Please check your email
```

## Q3 · Blocks: alt, opt, loop, par, critical

```mermaid
sequenceDiagram
    A->>B: request
    alt success
        B-->>A: 200
    else failure
        B-->>A: 500
    end
    opt cache enabled
        A->>A: store
    end
    loop every minute
        A->>B: poll
    end
    par one
        A->>B: x
    and two
        A->>C: y
    end
```

## Q4 · Notes, activation, autonumber, self-message

```mermaid
sequenceDiagram
    autonumber
    A->>+B: call
    Note right of B: thinking
    B->>B: internal
    B-->>-A: return
    Note over A,B: shared note
```

# 12. Class diagrams

## C1 · Baseline inheritance

```mermaid
classDiagram
    Animal <|-- Dog
    Animal <|-- Cat
    Animal : +String name
    Animal : +int age
    Animal : +makeSound()
    class Dog {
        +fetch()
    }
    class Cat {
        +climb()
    }
```

## C2 · All relationship types

```mermaid
classDiagram
    A <|-- B : inheritance
    C *-- D : composition
    E o-- F : aggregation
    G --> H : association
    I -- J : link
    K ..> L : dependency
    M ..|> N : realisation
    O .. P : dashed link
```

## C3 · Larger model with cardinalities

```mermaid
classDiagram
    class Order {
        +int id
        +Date placed
        +total() Money
    }
    class Customer {
        +String name
        +orders() List~Order~
    }
    class LineItem {
        +int qty
    }
    class Product {
        +String sku
        +Money price
    }
    class Payment {
        <<interface>>
        +pay()
    }
    Customer "1" --> "*" Order : places
    Order "1" *-- "1..*" LineItem
    LineItem "*" --> "1" Product
    Order --> Payment
    Payment <|.. Card
    Payment <|.. Invoice
```
