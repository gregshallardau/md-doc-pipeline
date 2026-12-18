---
title: Mermaid chart stress test
---

# Mermaid chart stress test

Every Mermaid *data* chart md-doc draws, with many variants of each: normal data, edge cases
(tiny slices, zeros, negatives, huge and fractional numbers, very long labels, many categories,
single points) and options (titles, `showData`, axis ranges, horizontal, several series, dark theme).
Each heading says **what the case is meant to check**, so you can note what looks wrong against it.

Reference the case by its number (for example **P7**) when giving feedback.

# 1. Pie

## P1 · Baseline, five slices

```mermaid
pie title Revenue by region
    "North" : 42
    "South" : 23
    "East" : 18
    "West" : 11
    "Other markets" : 6
```

## P2 · `showData` (values in the legend)

```mermaid
pie showData title Headcount by team
    "Engineering" : 48
    "Sales" : 31
    "Support" : 22
    "Operations" : 14
```

## P3 · No title

```mermaid
pie
    "Yes" : 70
    "No" : 30
```

## P4 · Two slices, 50/50

```mermaid
pie title Even split
    "Left" : 50
    "Right" : 50
```

## P5 · One slice dominates, others tiny (do the small labels collide?)

```mermaid
pie showData title Tiny slices
    "Main" : 940
    "Alpha" : 22
    "Beta" : 14
    "Gamma" : 9
    "Delta" : 6
    "Epsilon" : 4
    "Zeta" : 2
    "Eta" : 1
```

## P6 · A single slice (100%)

```mermaid
pie title Everything
    "All of it" : 100
```

## P7 · Many slices (14), palette must stay distinguishable

```mermaid
pie showData title Fourteen categories
    "Alpha" : 12
    "Bravo" : 11
    "Charlie" : 10
    "Delta" : 9
    "Echo" : 9
    "Foxtrot" : 8
    "Golf" : 7
    "Hotel" : 7
    "India" : 6
    "Juliet" : 5
    "Kilo" : 5
    "Lima" : 4
    "Mike" : 4
    "November" : 3
```

## P8 · Very long labels and a long title

```mermaid
pie showData title Share of the total annual operating budget allocated across all business units and regions
    "Research and development of new products and services" : 35
    "Sales, marketing and customer acquisition programmes" : 28
    "General and administrative overhead including legal, finance and HR" : 20
    "Capital expenditure on facilities, equipment and infrastructure" : 17
```

## P9 · Decimal values

```mermaid
pie showData title Decimals
    "A" : 33.333
    "B" : 33.333
    "C" : 33.334
    "D" : 0.5
```

## P10 · Huge numbers

```mermaid
pie showData title Population (people)
    "City A" : 8336817
    "City B" : 3979576
    "City C" : 2693976
    "City D" : 2320268
```

## P11 · A zero-value slice

```mermaid
pie showData title With a zero
    "Open" : 10
    "Closed" : 0
    "Pending" : 5
```

## P12 · Unicode, symbols and quotes in labels

```mermaid
pie showData title Café & Zürich: "special" <chars>
    "Straße / Weg" : 30
    "Ünïcödé ✓" : 25
    "R&D (2025)" : 25
    "50% off" : 20
```

# 2. Donut

## D1 · Baseline

```mermaid
donut showData
    "Done" : 64
    "In progress" : 24
    "Blocked" : 12
```

## D2 · With a title, no data labels

```mermaid
donut title Ticket status
    "Resolved" : 120
    "Open" : 45
    "Escalated" : 15
```

## D3 · Many slices

```mermaid
donut showData title Spend by category
    "Software" : 22
    "Hardware" : 18
    "Travel" : 14
    "Training" : 11
    "Marketing" : 10
    "Legal" : 8
    "Facilities" : 7
    "Misc" : 5
    "Contingency" : 3
    "Other" : 2
```

## D4 · Tiny slices beside one big one

```mermaid
donut showData title Skewed
    "Core" : 980
    "Add-on A" : 12
    "Add-on B" : 6
    "Add-on C" : 2
```

## D5 · Single slice

```mermaid
donut title One value
    "Complete" : 100
```

# 3. Bar and line (`xychart-beta`)

## B1 · Baseline bar + line

```mermaid
xychart-beta
    title "Quarterly revenue"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Revenue ($K)"
    bar [120, 145, 160, 190]
    line [110, 140, 150, 170]
```

## B2 · Bars only

```mermaid
xychart-beta
    title "Bars only"
    x-axis [Mon, Tue, Wed, Thu, Fri]
    y-axis "Tickets"
    bar [34, 52, 41, 63, 28]
```

## B3 · Line only

```mermaid
xychart-beta
    title "Line only"
    x-axis [Jan, Feb, Mar, Apr, May, Jun]
    y-axis "Visitors"
    line [1200, 1350, 1280, 1600, 1710, 1900]
```

## B4 · Explicit y range

```mermaid
xychart-beta
    title "Fixed axis 0 to 500"
    x-axis [A, B, C, D]
    y-axis "Score" 0 --> 500
    bar [120, 240, 310, 450]
```

## B5 · Range that clips the data (what happens to 450?)

```mermaid
xychart-beta
    title "Axis 0 to 300, data to 450"
    x-axis [A, B, C, D]
    y-axis "Score" 0 --> 300
    bar [120, 240, 310, 450]
```

## B6 · Negative values

```mermaid
xychart-beta
    title "Profit and loss"
    x-axis [Q1, Q2, Q3, Q4, Q5, Q6]
    y-axis "Profit ($K)"
    bar [40, -25, 15, -60, 30, 55]
```

## B7 · Negative range with a line crossing zero

```mermaid
xychart-beta
    title "Change vs target"
    x-axis [Jan, Feb, Mar, Apr, May, Jun]
    y-axis "Delta" -50 --> 50
    bar [-20, -5, 10, 25, 35, 15]
    line [-30, -10, 0, 15, 30, 20]
```

## B8 · Horizontal bars

```mermaid
xychart-beta horizontal
    title "Horizontal"
    x-axis [Alpha, Bravo, Charlie, Delta, Echo]
    y-axis "Count"
    bar [12, 45, 31, 58, 22]
```

## B9 · Several bar series and several lines

```mermaid
xychart-beta
    title "Three bars, two lines"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Units"
    bar [50, 60, 55, 70]
    bar [40, 45, 62, 58]
    bar [30, 35, 38, 49]
    line [45, 50, 52, 60]
    line [35, 42, 48, 55]
```

## B10 · Many categories (24), do the x labels collide?

```mermaid
xychart-beta
    title "Hourly load"
    x-axis [00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]
    y-axis "Requests"
    bar [12, 9, 7, 6, 8, 14, 30, 62, 88, 95, 90, 87, 92, 94, 91, 85, 80, 76, 60, 44, 33, 25, 18, 14]
    line [12, 9, 7, 6, 8, 14, 30, 62, 88, 95, 90, 87, 92, 94, 91, 85, 80, 76, 60, 44, 33, 25, 18, 14]
```

## B11 · Long category labels

```mermaid
xychart-beta
    title "Long category names"
    x-axis ["Customer onboarding", "Billing and invoicing", "Platform reliability", "Security and compliance", "Mobile experience"]
    y-axis "Open issues"
    bar [18, 27, 9, 14, 22]
```

## B12 · Long labels, horizontal

```mermaid
xychart-beta horizontal
    title "Long category names, horizontal"
    x-axis ["Customer onboarding", "Billing and invoicing", "Platform reliability", "Security and compliance", "Mobile experience"]
    y-axis "Open issues"
    bar [18, 27, 9, 14, 22]
```

## B13 · Large values (axis tick formatting)

```mermaid
xychart-beta
    title "Large numbers"
    x-axis [2021, 2022, 2023, 2024, 2025]
    y-axis "Revenue"
    bar [1250000, 3400000, 8900000, 15200000, 31750000]
```

## B14 · Small fractional values

```mermaid
xychart-beta
    title "Conversion rate"
    x-axis [A, B, C, D, E]
    y-axis "Rate" 0 --> 0.1
    bar [0.012, 0.034, 0.027, 0.058, 0.071]
    line [0.015, 0.03, 0.03, 0.055, 0.07]
```

## B15 · Single data point

```mermaid
xychart-beta
    title "One bar"
    x-axis [Only]
    y-axis "Value"
    bar [42]
```

## B16 · All values equal

```mermaid
xychart-beta
    title "Flat"
    x-axis [A, B, C, D]
    y-axis "Value"
    bar [10, 10, 10, 10]
    line [10, 10, 10, 10]
```

## B17 · All zeros

```mermaid
xychart-beta
    title "Nothing yet"
    x-axis [A, B, C]
    y-axis "Value"
    bar [0, 0, 0]
```

## B18 · No title, no axis titles

```mermaid
xychart-beta
    x-axis [A, B, C, D]
    bar [3, 7, 4, 9]
```

## B19 · Numeric x axis range

```mermaid
xychart-beta
    title "Numeric x range"
    x-axis "Year" 2020 --> 2025
    y-axis "Users" 0 --> 1000
    line [120, 240, 410, 560, 780, 910]
```

# 4. Gauge

## G1 · Baseline

```mermaid
gauge
    title Customer satisfaction
    value: 72
    max: 100
```

## G2 · With label, min and max

```mermaid
gauge
    title Temperature
    value: 21.5
    min: -10
    max: 40
    label: °C
```

## G3 · Empty (0)

```mermaid
gauge
    title Progress
    value: 0
    max: 100
```

## G4 · Full (100%)

```mermaid
gauge
    title Complete
    value: 100
    max: 100
```

## G5 · Over the maximum

```mermaid
gauge
    title Over target
    value: 130
    max: 100
```

## G6 · Below the minimum

```mermaid
gauge
    title Under range
    value: -20
    min: 0
    max: 100
```

## G7 · Large scale

```mermaid
gauge
    title Throughput
    value: 8750
    max: 10000
    label: req/s
```

## G8 · No title

```mermaid
gauge
    value 35
    max 50
```

## G9 · Very long title

```mermaid
gauge
    title Overall customer satisfaction across all regions, products and support channels this quarter
    value: 64
    max: 100
```

# 5. Quadrant chart

## Q1 · Baseline

```mermaid
quadrantChart
    title Reach and engagement
    x-axis Low Reach --> High Reach
    y-axis Low Engagement --> High Engagement
    quadrant-1 We should expand
    quadrant-2 Need to promote
    quadrant-3 Re-evaluate
    quadrant-4 May be improved
    Campaign A: [0.3, 0.6]
    Campaign B: [0.45, 0.23]
    Campaign C: [0.57, 0.69]
    Campaign D: [0.78, 0.34]
    Campaign E: [0.40, 0.34]
    Campaign F: [0.35, 0.78]
```

## Q2 · Crowded points (do labels overlap?)

```mermaid
quadrantChart
    title Clustered
    x-axis Low --> High
    y-axis Low --> High
    quadrant-1 Q1
    quadrant-2 Q2
    quadrant-3 Q3
    quadrant-4 Q4
    Item one: [0.50, 0.50]
    Item two: [0.52, 0.51]
    Item three: [0.51, 0.53]
    Item four: [0.49, 0.49]
    Item five: [0.53, 0.48]
    Item six: [0.48, 0.52]
```

## Q3 · Points on the edges and corners

```mermaid
quadrantChart
    title Edges
    x-axis Left --> Right
    y-axis Bottom --> Top
    quadrant-1 Top right
    quadrant-2 Top left
    quadrant-3 Bottom left
    quadrant-4 Bottom right
    Corner TL: [0.0, 1.0]
    Corner TR: [1.0, 1.0]
    Corner BL: [0.0, 0.0]
    Corner BR: [1.0, 0.0]
    Centre: [0.5, 0.5]
```

## Q4 · Styled points

```mermaid
quadrantChart
    title Styled points
    x-axis Cost --> Value
    y-axis Effort --> Impact
    quadrant-1 Do now
    quadrant-2 Plan
    quadrant-3 Drop
    quadrant-4 Quick wins
    Big: [0.7, 0.8] radius: 18, color: #2563eb
    Small: [0.2, 0.3] radius: 6, color: #dc2626
    Outlined: [0.4, 0.6] radius: 12, color: #ffffff, stroke-color: #16a34a, stroke-width: 3px
```

## Q5 · Long axis and quadrant labels

```mermaid
quadrantChart
    title A fairly long quadrant chart title for wrapping behaviour
    x-axis Low strategic alignment with company goals --> High strategic alignment with company goals
    y-axis Low delivery confidence --> High delivery confidence
    quadrant-1 Invest heavily and accelerate
    quadrant-2 Validate before committing
    quadrant-3 Stop or deprioritise
    quadrant-4 Maintain and monitor closely
    Platform migration: [0.8, 0.7]
    Loyalty programme refresh: [0.3, 0.8]
    Legacy decommissioning: [0.2, 0.2]
    Partner API: [0.7, 0.3]
```

# 6. Radar

## R1 · Baseline, two series

```mermaid
radar-beta
    title Skills
    axis a["Strategy"], b["Delivery"], c["Quality"], d["Speed"], e["Cost"]
    curve x["Team A"]{4, 3, 5, 2, 3}
    curve y["Team B"]{2, 5, 3, 4, 4}
    max 5
```

## R2 · Three series, polygon graticule, ticks

```mermaid
radar-beta
    title Vendor comparison
    axis p["Price"], q["Support"], r["Features"], s["Security"], t["Uptime"], u["Docs"]
    curve v1["Vendor 1"]{70, 60, 80, 90, 85, 50}
    curve v2["Vendor 2"]{55, 85, 65, 70, 95, 75}
    curve v3["Vendor 3"]{90, 40, 50, 60, 70, 90}
    graticule polygon
    ticks 4
    max 100
```

## R3 · Three axes (minimum)

```mermaid
radar-beta
    title Triangle
    axis a["Alpha"], b["Beta"], c["Gamma"]
    curve s["Series"]{3, 5, 4}
    max 5
```

## R4 · Many axes (12)

```mermaid
radar-beta
    title Twelve axes
    axis a1["Jan"], a2["Feb"], a3["Mar"], a4["Apr"], a5["May"], a6["Jun"], a7["Jul"], a8["Aug"], a9["Sep"], a10["Oct"], a11["Nov"], a12["Dec"]
    curve s["Rainfall"]{8, 6, 7, 5, 4, 3, 2, 3, 5, 7, 9, 10}
    max 10
```

## R5 · Long axis labels

```mermaid
radar-beta
    title Capabilities
    axis a["Stakeholder engagement and communication"], b["Technical architecture"], c["Operational excellence and resilience"], d["Commercial awareness"], e["People leadership"]
    curve s["Current"]{3, 4, 2, 3, 5}
    curve t["Target"]{5, 5, 4, 4, 5}
    max 5
```

## R6 · Min above zero, no legend

```mermaid
radar-beta
    title Offset scale
    axis a["A"], b["B"], c["C"], d["D"], e["E"]
    curve s["Series"]{60, 75, 90, 70, 80}
    min 50
    max 100
    showLegend false
```

## R7 · Values by axis name

```mermaid
radar-beta
    title By axis name
    axis a["North"], b["South"], c["East"], d["West"]
    curve s["Sales"]{a: 10, b: 7, c: 9, d: 4}
    max 10
```

# 7. Sankey

## S1 · Baseline

```mermaid
sankey-beta

Agricultural 'waste',Bio-conversion,124.729
Bio-conversion,Liquid,0.597
Bio-conversion,Solid,26.862
Bio-conversion,Gas,280.322
Biofuel imports,Liquid,35
Coal imports,Coal,11.606
Coal,Solid,75.571
Gas imports,Gas,40.858
Gas,Heating,70
Liquid,Heating,10
Solid,Heating,50
```

## S2 · Simple three-stage flow

```mermaid
sankey-beta

Budget,Staff,60
Budget,Software,25
Budget,Travel,15
Staff,Engineering,40
Staff,Sales,20
Software,Engineering,15
Software,Sales,10
```

## S3 · Many tiny flows beside one huge one

```mermaid
sankey-beta

Input,Main,950
Input,A,10
Input,B,8
Input,C,6
Input,D,4
Input,E,2
```

## S4 · Long node names

```mermaid
sankey-beta

"Enterprise customer subscriptions","Recurring revenue",70
"Small business subscriptions","Recurring revenue",25
"Professional services and consulting","One-off revenue",30
"Recurring revenue","Total revenue and income",95
"One-off revenue","Total revenue and income",30
```

## S5 · Values shown, target-coloured links

```mermaid
---
config:
  sankey:
    showValues: true
    linkColor: target
---
sankey-beta

Source,Alpha,50
Source,Beta,30
Source,Gamma,20
Alpha,End,50
Beta,End,30
Gamma,End,20
```

## S6 · Fixed link colour, wider nodes

```mermaid
---
config:
  sankey:
    linkColor: "#2563eb"
    nodeWidth: 24
    nodePadding: 30
---
sankey-beta

Left1,Mid,10
Left2,Mid,20
Left3,Mid,5
Mid,Right1,15
Mid,Right2,20
```

# 8. Treemap

## T1 · Baseline

```mermaid
treemap-beta
"Products"
    "Electronics"
        "Phones": 50
        "Computers": 30
        "Accessories": 20
    "Clothing"
        "Men's": 40
        "Women's": 40
"Services"
    "Support": 35
    "Training": 15
```

## T2 · Flat list of leaves

```mermaid
treemap-beta
"Root"
    "A": 40
    "B": 25
    "C": 15
    "D": 10
    "E": 6
    "F": 4
```

## T3 · Deep nesting (4 levels)

```mermaid
treemap-beta
"Company"
    "Region"
        "Country"
            "City A": 30
            "City B": 20
        "Country 2"
            "City C": 25
            "City D": 5
    "Region 2"
        "Country 3"
            "City E": 40
```

## T4 · Tiny leaves (labels must not overflow cells)

```mermaid
treemap-beta
"Budget"
    "Big": 900
    "Medium": 60
    "Small": 20
    "Tiny": 8
    "Minute": 3
    "Trace": 1
```

## T5 · Currency value format

```mermaid
---
config:
  treemap:
    valueFormat: "$,.0f"
---
treemap-beta
"Revenue"
    "Product": 1250000
    "Services": 480000
    "Licensing": 220000
```

## T6 · Percent value format

```mermaid
---
config:
  treemap:
    valueFormat: ".1%"
---
treemap-beta
"Share"
    "A": 0.45
    "B": 0.30
    "C": 0.15
    "D": 0.10
```

## T7 · Long names

```mermaid
treemap-beta
"Annual operating expenditure"
    "Research, development and prototyping of new product lines"
        "Hardware engineering and manufacturing design": 30
        "Software engineering and platform development": 45
    "Customer success, support and account management"
        "Tier one support": 12
        "Tier two and escalations": 8
```

# 9. Gantt

## GA1 · Baseline

```mermaid
gantt
    title Project plan
    dateFormat YYYY-MM-DD
    section Design
    Research        :done, r1, 2026-01-05, 10d
    Wireframes      :done, r2, after r1, 7d
    section Build
    Backend         :active, b1, 2026-01-26, 20d
    Frontend        :b2, after b1, 15d
    section Launch
    Testing         :crit, t1, after b2, 10d
    Go live         :milestone, m1, after t1, 0d
```

## GA2 · Many sections and tasks

```mermaid
gantt
    title Programme
    dateFormat YYYY-MM-DD
    section Discovery
    Interviews      :a1, 2026-02-01, 7d
    Audit           :a2, 2026-02-03, 9d
    Synthesis       :a3, after a2, 5d
    section Strategy
    Vision          :b1, after a3, 6d
    Roadmap         :b2, after b1, 8d
    section Delivery
    Sprint 1        :c1, after b2, 14d
    Sprint 2        :c2, after c1, 14d
    Sprint 3        :c3, after c2, 14d
    section Rollout
    Pilot           :d1, after c3, 10d
    Wave 1          :d2, after d1, 10d
    Wave 2          :d3, after d2, 10d
    Close           :milestone, d4, after d3, 0d
```

## GA3 · Very short and very long bars together

```mermaid
gantt
    title Wide range of durations
    dateFormat YYYY-MM-DD
    section Mixed
    One day         :a, 2026-03-01, 1d
    Two days        :b, 2026-03-02, 2d
    One month       :c, 2026-03-01, 30d
    Six months      :d, 2026-03-01, 180d
```

## GA4 · Long task names

```mermaid
gantt
    title Long names
    dateFormat YYYY-MM-DD
    section Workstream
    Migrate the legacy billing platform to the new subscription engine :a, 2026-04-01, 30d
    Decommission on-premise reporting servers and archive data :b, after a, 20d
    Train regional support teams on the new escalation process :c, 2026-04-10, 25d
```

## GA5 · Overlapping parallel tasks, dependencies

```mermaid
gantt
    title Parallel work
    dateFormat YYYY-MM-DD
    section Track A
    A1 :a1, 2026-05-01, 10d
    A2 :a2, after a1, 10d
    section Track B
    B1 :b1, 2026-05-03, 15d
    B2 :b2, after b1, 5d
    section Join
    Merge :crit, m, after a2 b2, 7d
```

## GA6 · Explicit end dates, axis format

```mermaid
gantt
    title End dates
    dateFormat YYYY-MM-DD
    axisFormat %b %d
    section Phase
    Alpha :2026-06-01, 2026-06-20
    Beta  :2026-06-15, 2026-07-10
    GA    :2026-07-05, 2026-07-31
```

## GA7 · Spanning a year boundary

```mermaid
gantt
    title Year end
    dateFormat YYYY-MM-DD
    section Freeze
    Code freeze   :crit, 2026-12-10, 2027-01-10
    Holiday cover :2026-12-20, 2027-01-05
    Return        :milestone, 2027-01-11, 0d
```

# 10. Timeline

## TL1 · Baseline

```mermaid
timeline
    title History of the company
    2019 : Founded
    2020 : First product : Seed funding
    2022 : Series A : 50 employees
    2024 : International expansion
```

## TL2 · Sections

```mermaid
timeline
    title Roadmap
    section 2026
        Q1 : Discovery
        Q2 : Build : Pilot
    section 2027
        Q1 : Launch
        Q2 : Scale : Optimise : Review
```

## TL3 · Many periods

```mermaid
timeline
    title Twelve periods
    Jan : A
    Feb : B
    Mar : C
    Apr : D
    May : E
    Jun : F
    Jul : G
    Aug : H
    Sep : I
    Oct : J
    Nov : K
    Dec : L
```

## TL4 · Long event text

```mermaid
timeline
    title Long events
    2024 : Completed a comprehensive review of the legacy platform and its dependencies : Agreed the migration approach with all regional stakeholders
    2025 : Delivered the first production release to the pilot customers in three countries
```

# 11. User journey

## J1 · Baseline

```mermaid
journey
    title My working day
    section Go to work
      Make tea: 5: Me
      Go upstairs: 3: Me
      Do work: 1: Me, Cat
    section Go home
      Go downstairs: 5: Me
      Sit down: 5: Me
```

## J2 · All scores 1 to 5, several actors

```mermaid
journey
    title Customer onboarding
    section Sign up
      Find the site: 4: Customer
      Create an account: 2: Customer, Support
      Verify email: 3: Customer
    section First use
      Complete setup: 1: Customer, Support, Success
      First report: 5: Customer
      Invite team: 4: Customer, Success
    section Renewal
      Review usage: 3: Customer, Success
      Renew: 5: Customer
```

# 12. Dark theme

## K1 · Pie, dark

```mermaid
%%{init: {"theme": "dark"}}%%
pie showData title Dark pie
    "A" : 40
    "B" : 30
    "C" : 20
    "D" : 10
```

## K2 · Bar and line, dark

```mermaid
%%{init: {"theme": "dark"}}%%
xychart-beta
    title "Dark bars"
    x-axis [Q1, Q2, Q3, Q4]
    y-axis "Revenue"
    bar [120, 145, 160, 190]
    line [110, 140, 150, 170]
```

## K3 · Gauge, dark

```mermaid
%%{init: {"theme": "dark"}}%%
gauge
    title Dark gauge
    value: 72
    max: 100
```

## K4 · Radar, dark

```mermaid
%%{init: {"theme": "dark"}}%%
radar-beta
    title Dark radar
    axis a["A"], b["B"], c["C"], d["D"], e["E"]
    curve s["One"]{4, 3, 5, 2, 3}
    curve t["Two"]{2, 5, 3, 4, 4}
    max 5
```

# 13. Page-flow cases

## F1 · Chart straight after body text

A paragraph immediately before a chart, to check spacing above the figure.

```mermaid
pie title After text
    "A" : 3
    "B" : 2
```

A paragraph immediately after, to check spacing below the figure.

## F2 · Two charts back to back

```mermaid
pie title First
    "A" : 3
    "B" : 2
```

```mermaid
donut title Second
    "A" : 3
    "B" : 2
```

## F3 · Chart inside a list

1. First step, then a chart:

   ```mermaid
   pie title In a list
       "A" : 3
       "B" : 2
   ```

2. Second step.

## F4 · Chart inside a blockquote

> A quoted note with a chart below it.
>
> ```mermaid
> gauge
>     title Quoted gauge
>     value: 40
>     max: 100
> ```

## F5 · Chart in a table cell (usually not supported, check what happens)

| Chart | Notes |
| --- | --- |
| Pie | Text beside it |
| Bar | More text |
