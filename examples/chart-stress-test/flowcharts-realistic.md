---
title: Realistic complex flowcharts
---

# Realistic complex flowcharts

Production-style diagrams: several branches straight off the first node, multiple entry points, decisions inside
decisions, branches that rejoin and loop back, subgraphs with cross-links, long real labels. Quote the ID
(for example **R4**) with feedback.

## R1 · Start node fans out five ways immediately

```mermaid
flowchart TD
    Start([Incoming ticket]) --> Email[Email]
    Start --> Phone[Phone call]
    Start --> Chat[Live chat]
    Start --> Portal[Customer portal]
    Start --> Social[Social media mention]
    Email --> Triage{Triage}
    Phone --> Triage
    Chat --> Triage
    Portal --> Triage
    Social --> Triage
    Triage -->|Billing| Billing[Billing team]
    Triage -->|Technical| Tech[Technical support]
    Triage -->|Account| Acct[Account management]
    Triage -->|Complaint| Escal[Escalations]
    Billing --> Resolve{Resolved?}
    Tech --> Resolve
    Acct --> Resolve
    Escal --> Resolve
    Resolve -->|Yes| Close([Close and survey])
    Resolve -->|No| Triage
```

## R2 · Multiple entry points and multiple exits

```mermaid
flowchart LR
    A1([Web signup]) --> V{Email verified?}
    A2([Mobile signup]) --> V
    A3([Partner import]) --> M[Map partner fields]
    A4([Admin invite]) --> P[Provision directly]
    M --> D{Duplicate?}
    D -->|Yes| Merge[Merge records]
    D -->|No| V
    Merge --> Done2([Existing account updated])
    V -->|No| Send[Send verification email]
    Send --> W[Wait for click]
    W -->|Clicked| V
    W -->|Expired after 48h| Purge([Purge pending account])
    V -->|Yes| KYC{KYC required?}
    KYC -->|Yes| Doc[Collect documents] --> Rev[Manual review]
    KYC -->|No| P
    Rev -->|Approved| P
    Rev -->|Rejected| Rej([Rejected, notify user])
    P --> Welcome([Welcome email sent])
```

## R3 · CI/CD pipeline with parallel stages and gates

```mermaid
flowchart LR
    Commit[Commit pushed] --> Lint[Lint]
    Commit --> Unit[Unit tests]
    Commit --> Sec[Dependency scan]
    Commit --> Build[Build image]
    Lint --> Gate1{All checks green?}
    Unit --> Gate1
    Sec --> Gate1
    Build --> Gate1
    Gate1 -->|No| Notify[Notify author]
    Notify --> Fix[Fix and push again]
    Fix --> Commit
    Gate1 -->|Yes| Stage[Deploy to staging]
    Stage --> E2E[End-to-end tests]
    Stage --> Perf[Performance tests]
    Stage --> Pen[Security scan]
    E2E --> Gate2{Release approved?}
    Perf --> Gate2
    Pen --> Gate2
    Gate2 -->|No| Rollback[Tear down staging]
    Gate2 -->|Yes| Canary[Canary 5%]
    Canary --> Health{Healthy for 15 min?}
    Health -->|No| Auto[Automatic rollback] --> Notify
    Health -->|Yes| Full[Roll out to 100%]
    Full --> Tag[Tag release]
```

## R4 · Incident response, subgraphs with cross-links

```mermaid
flowchart TD
    subgraph Detect[Detection]
        Alert[Monitoring alert] --> Page[Page on-call]
        Report[Customer report] --> Page
        Page --> Ack{Acknowledged in 5 min?}
        Ack -->|No| Esc[Escalate to secondary]
        Esc --> Ack
    end
    subgraph Assess[Assessment]
        Ack -->|Yes| Sev{Severity}
        Sev -->|SEV1| War[Open war room]
        Sev -->|SEV2| Chan[Open incident channel]
        Sev -->|SEV3| Ticket[Create ticket]
    end
    subgraph Fix[Mitigation]
        War --> Mit[Apply mitigation]
        Chan --> Mit
        Mit --> Ver{Service restored?}
        Ver -->|No| Mit
        Ver -->|Yes| Mon[Monitor for 30 min]
    end
    subgraph After[Follow-up]
        Mon --> PM[Post-mortem]
        Ticket --> PM
        PM --> Actions[Track action items]
    end
    War -.->|Comms lead| Status[Update status page]
    Chan -.-> Status
    Status -.-> Mon
```

## R5 · Approval workflow with delegation and timeouts

```mermaid
flowchart TD
    Req[Purchase request submitted] --> Amt{Amount}
    Amt -->|under 1,000| Mgr[Line manager]
    Amt -->|1,000 to 10,000| Dept[Department head]
    Amt -->|over 10,000| Fin[Finance director]
    Mgr --> D1{Decision}
    Dept --> D2{Decision}
    Fin --> D3{Decision}
    D1 -->|Approve| PO[Raise purchase order]
    D2 -->|Approve| PO
    D3 -->|Approve| Board{Over 100,000?}
    Board -->|Yes| Bd[Board approval]
    Board -->|No| PO
    Bd -->|Approve| PO
    D1 -->|Reject| Back[Return to requester]
    D2 -->|Reject| Back
    D3 -->|Reject| Back
    Bd -->|Reject| Back
    Mgr -.->|no response in 3 days| Deleg[Delegate]
    Dept -.->|no response in 5 days| Deleg
    Fin -.->|no response in 5 days| Deleg
    Deleg --> Amt
    Back --> Edit[Requester edits] --> Req
    PO --> Order[Order placed] --> Recv[Goods received] --> Pay[Invoice paid]
```

## R6 · Data pipeline with several sources, subgraphs and fan-in

```mermaid
flowchart LR
    subgraph Sources
        S1[(CRM)]
        S2[(Billing DB)]
        S3[Web analytics]
        S4[Support tickets]
        S5[Partner SFTP]
    end
    subgraph Ingest[Ingestion]
        I1[CDC stream]
        I2[Batch extract]
        I3[Event collector]
        I4[File watcher]
    end
    subgraph Lake[Data lake]
        Raw[(Raw zone)]
        Clean[(Cleansed zone)]
        Curated[(Curated zone)]
    end
    subgraph Compute[Processing]
        Val[Validate schema]
        Dedup[Deduplicate]
        Join[Join entities]
        ML[Feature engineering]
    end
    subgraph Serve[Consumption]
        BI[BI dashboards]
        API[Data API]
        Model[ML models]
        Export[Scheduled exports]
    end
    S1 --> I1
    S2 --> I1
    S2 --> I2
    S3 --> I3
    S4 --> I2
    S5 --> I4
    I1 --> Raw
    I2 --> Raw
    I3 --> Raw
    I4 --> Raw
    Raw --> Val
    Val -->|valid| Dedup
    Val -->|invalid| Quar[(Quarantine)]
    Quar -.->|fixed and replayed| Raw
    Dedup --> Clean
    Clean --> Join
    Join --> Curated
    Curated --> ML
    ML --> Model
    Curated --> BI
    Curated --> API
    Curated --> Export
```

## R7 · Decision tree three levels deep

```mermaid
flowchart TD
    Q1{Is the customer an existing account?}
    Q1 -->|Yes| Q2{Active subscription?}
    Q1 -->|No| Q3{Business or personal?}
    Q2 -->|Yes| Q4{Within contract term?}
    Q2 -->|No| Q5{Lapsed more than 90 days?}
    Q3 -->|Business| Q6{More than 50 seats?}
    Q3 -->|Personal| A1[Self-service checkout]
    Q4 -->|Yes| A2[Upsell add-ons]
    Q4 -->|No| A3[Renewal offer]
    Q5 -->|Yes| A4[Win-back campaign]
    Q5 -->|No| A5[Reactivate with discount]
    Q6 -->|Yes| A6[Enterprise sales team]
    Q6 -->|No| Q7{Needs custom integration?}
    Q7 -->|Yes| A7[Solutions engineer]
    Q7 -->|No| A8[Inside sales]
```

## R8 · Microservice architecture, cross-cutting links

```mermaid
flowchart TB
    subgraph Clients
        Web[Web app]
        Mob[Mobile app]
        Third[Third-party API clients]
    end
    subgraph Edge
        CDN[CDN]
        WAF[Web application firewall]
        GW[API gateway]
    end
    subgraph Services
        Auth[Auth service]
        Users[User service]
        Orders[Order service]
        Pay[Payment service]
        Inv[Inventory service]
        Notif[Notification service]
        Search[Search service]
    end
    subgraph Data
        PG[(PostgreSQL)]
        Redis[(Redis cache)]
        ES[(Elasticsearch)]
        S3[(Object storage)]
        MQ[[Message queue]]
    end
    Web --> CDN --> WAF
    Mob --> WAF
    Third --> WAF
    WAF --> GW
    GW --> Auth
    GW --> Users
    GW --> Orders
    GW --> Search
    Auth --> Redis
    Auth --> Users
    Users --> PG
    Orders --> PG
    Orders --> Pay
    Orders --> Inv
    Orders --> MQ
    Pay --> MQ
    Inv --> PG
    MQ --> Notif
    MQ --> Search
    Search --> ES
    Notif --> S3
    Pay -.->|webhook| Orders
```

## R9 · Order fulfilment with exceptions and loops

```mermaid
flowchart TD
    O([Order placed]) --> Fraud{Fraud check}
    Fraud -->|Flagged| Manual[Manual review]
    Fraud -->|Clear| Stock{All items in stock?}
    Manual -->|Approve| Stock
    Manual -->|Reject| Cancel([Cancel and refund])
    Stock -->|Yes| Pick[Pick and pack]
    Stock -->|Partial| Split{Ship partial?}
    Stock -->|None| Back[Backorder]
    Split -->|Yes| Pick
    Split -->|No| Back
    Back --> Wait[Wait for restock]
    Wait --> Stock
    Pick --> Qc{Quality check}
    Qc -->|Fail| Repack[Repack] --> Qc
    Qc -->|Pass| Label[Print label]
    Label --> Carrier{Carrier}
    Carrier -->|Express| DHL[Express courier]
    Carrier -->|Standard| Post[National post]
    Carrier -->|Freight| Fr[Freight forwarder]
    DHL --> Track[Tracking updates]
    Post --> Track
    Fr --> Track
    Track --> Del{Delivered?}
    Del -->|Yes| Fin([Order complete])
    Del -->|Failed attempt| Retry[Reschedule delivery]
    Retry --> Del
    Del -->|Lost| Claim[Open carrier claim] --> Pick
```

## R10 · Hiring process with every branch ending somewhere different

```mermaid
flowchart LR
    Open([Role approved]) --> Post[Post vacancy]
    Open --> Agency[Brief agencies]
    Open --> Ref[Employee referrals]
    Post --> Apps[Applications]
    Agency --> Apps
    Ref --> Apps
    Apps --> Screen{CV screen}
    Screen -->|No| Decline1([Decline, keep on file])
    Screen -->|Maybe| Hold[Talent pool]
    Screen -->|Yes| Call[Recruiter call]
    Hold -.->|new role opens| Screen
    Call --> Tech{Technical interview}
    Tech -->|Fail| Decline2([Decline with feedback])
    Tech -->|Pass| Panel[Panel interview]
    Panel --> Case[Case study]
    Panel --> Culture[Culture interview]
    Case --> Debrief{Debrief}
    Culture --> Debrief
    Debrief -->|No hire| Decline3([Decline with feedback])
    Debrief -->|Hire| Offer[Make offer]
    Offer --> Neg{Accepted?}
    Neg -->|Counter| Comp[Compensation review] --> Offer
    Neg -->|Declined| Next[Next candidate] --> Debrief
    Neg -->|Yes| Contract[Contract and checks]
    Contract --> Start([Start date])
```

## R11 · Swimlane-style, flows crossing between lanes

```mermaid
flowchart TD
    subgraph Customer
        C1[Submit claim] --> C2[Upload evidence]
        C6[Receive payout]
        C7[Dispute decision]
    end
    subgraph Intake[Claims intake]
        I1[Register claim] --> I2{Complete?}
        I2 -->|No| I3[Request missing info]
    end
    subgraph Assess[Assessment]
        A1[Assign assessor] --> A2[Review evidence]
        A2 --> A3{Coverage confirmed?}
        A3 -->|Yes| A4[Calculate settlement]
        A3 -->|No| A5[Decline with reasons]
    end
    subgraph Finance
        F1[Approve payment] --> F2[Issue payout]
    end
    C2 --> I1
    I3 --> C2
    I2 -->|Yes| A1
    A4 --> F1
    F2 --> C6
    A5 --> C7
    C7 --> A2
```

## R12 · Authentication flow with many error paths

```mermaid
flowchart TD
    Login[Login page] --> Cred[Enter credentials]
    Login --> SSO[Sign in with SSO]
    Login --> Pass[Passkey]
    Login --> Reset[Forgot password]
    Cred --> Check{Credentials valid?}
    Check -->|No| Count{Failed attempts}
    Count -->|under 5| Err[Show error] --> Cred
    Count -->|5 or more| Lock[Lock account for 15 min] --> Mail[Notify owner by email]
    Check -->|Yes| MFA{MFA enrolled?}
    SSO --> IdP[Redirect to identity provider] --> Assert{Assertion valid?}
    Assert -->|No| Err2[SSO error page]
    Assert -->|Yes| Sess
    Pass --> Bio{Verified?}
    Bio -->|No| Err
    Bio -->|Yes| Sess
    MFA -->|No| Enrol[Prompt to enrol] --> Sess
    MFA -->|Yes| Code[Enter code] --> Code2{Code valid?}
    Code2 -->|No| Code
    Code2 -->|Yes| Sess[Create session]
    Reset --> Link[Email reset link] --> New[Choose new password] --> Cred
    Sess --> Home([Dashboard])
```

## R13 · Large layered diagram: 40 nodes

```mermaid
flowchart TD
    subgraph L1[Layer 1 · Channels]
        c1[Web] --- c2[iOS] --- c3[Android] --- c4[Kiosk] --- c5[Call centre]
    end
    subgraph L2[Layer 2 · Experience APIs]
        e1[Customer BFF]
        e2[Agent BFF]
        e3[Partner API]
    end
    subgraph L3[Layer 3 · Process APIs]
        p1[Onboarding]
        p2[Payments]
        p3[Lending]
        p4[Cards]
        p5[Fraud]
        p6[Notifications]
    end
    subgraph L4[Layer 4 · System APIs]
        s1[Core banking]
        s2[CRM]
        s3[Ledger]
        s4[KYC provider]
        s5[Card processor]
        s6[Scoring engine]
        s7[Email and SMS gateway]
    end
    c1 --> e1
    c2 --> e1
    c3 --> e1
    c4 --> e1
    c5 --> e2
    e1 --> p1
    e1 --> p2
    e1 --> p3
    e1 --> p4
    e2 --> p1
    e2 --> p2
    e2 --> p3
    e3 --> p2
    e3 --> p5
    p1 --> s2
    p1 --> s4
    p2 --> s1
    p2 --> s3
    p2 --> p5
    p3 --> s1
    p3 --> s6
    p4 --> s5
    p4 --> s1
    p5 --> s6
    p5 --> s3
    p6 --> s7
    p1 --> p6
    p2 --> p6
    p3 --> p6
```

## R14 · Same data, left to right, to check orientation handling

```mermaid
flowchart LR
    Start([Start]) --> A[Collect requirements]
    Start --> B[Review existing systems]
    Start --> C[Interview stakeholders]
    A --> D{Scope clear?}
    B --> D
    C --> D
    D -->|No| A
    D -->|Yes| E[Design solution]
    E --> F[Build prototype]
    E --> G[Write test plan]
    E --> H[Estimate cost]
    F --> I{Demo approved?}
    G --> I
    H --> J{Within budget?}
    I -->|No| F
    I -->|Yes| K[Develop]
    J -->|No| E
    J -->|Yes| K
    K --> L[Test]
    L --> M{Defects?}
    M -->|Yes| K
    M -->|No| N[Release]
    N --> O[Operate]
    O --> P[Retire]
```

## R15 · Very long, wordy labels throughout

```mermaid
flowchart TD
    A[The applicant submits a completed application form together with proof of identity, proof of address and the last three months of bank statements]
    A --> B{Do the submitted documents satisfy the minimum evidential requirements set out in the lending policy?}
    B -->|Yes, all documents are present and legible| C[The case is automatically allocated to the next available underwriter based on current workload and product expertise]
    B -->|No, one or more documents are missing, expired or illegible| D[An automated request is sent to the applicant listing precisely which documents must be re-submitted and by what date]
    D -->|Applicant responds within the allowed fourteen day window| B
    D -->|No response received before the deadline| E[The application is closed as withdrawn and the applicant is informed in writing of their right to re-apply]
    C --> F{Does the underwriter recommend approval, approval with conditions, or decline?}
    F -->|Approval| G[Offer letter generated and sent for customer signature]
    F -->|Approval with conditions| H[Conditions schedule generated and sent to the applicant's broker for confirmation]
    F -->|Decline| I[Decline letter generated including the principal reasons for the decision and details of how to complain]
```

## R16 · Mermaid-flavoured features all at once

```mermaid
flowchart TD
    classDef good fill:#d1fae5,stroke:#059669
    classDef bad fill:#fee2e2,stroke:#dc2626
    classDef neutral fill:#e0e7ff,stroke:#4f46e5
    S((Start)):::neutral --> A[Check inputs]
    A --> B{Valid?}
    B -->|yes| C[Process]:::good
    B -->|no| D[Reject]:::bad
    C --> E[(Save)]
    C --> F[/Log output/]
    E --> G[[Run sub-process]]
    F --> G
    D --> H>Raise alert]
    G --> I((End)):::neutral
    H --> I
    subgraph Audit
        direction LR
        X[Record] --> Y[Sign] --> Z[Archive]
    end
    G --> X
    D --> X
    linkStyle 0 stroke:#4f46e5,stroke-width:3px
```
