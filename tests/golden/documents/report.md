---
title: Golden Report
cover_page: true
cover_label: Golden fixture
cover_subtitle: Layout features that other changes must not move
cover_version: Version 1.0
cover_logo: logo.png
cover_bar_position: both
cover_stripe: true
page_header_bar: true
page_header_bar_height: 12mm
header_text: Golden Report
page_header_bar_logos:
  - path: logo.png
    position: right
section_bar: true
section_bar_headings: h1,h2
page_footnotes: true
callouts:
  warning: {label: WARNING, color: "#c0392b"}
  tip: {label: Tip, color: "#2e9e5b", background: "#e7f4ec"}
---
# Golden Report

## Text and lists

Body text with **bold**, *italic*, `inline code` and a [link](https://example.com).
A statement with a page footnote.[^first] Another sentence cites a second note.[^second]

- First bullet
- Second bullet with a longer line of text that has to wrap onto a second line in the
  text column so that the wrap point is part of the approved layout
    - Nested bullet
    - Another nested bullet
- Third bullet

An ordered list (a paragraph keeps it from joining the bullets above):

1. First step
2. Second step
    1. Sub-step one
    2. Sub-step two
3. Third step

Term
: A definition list entry.

[^first]: The first footnote, printed at the foot of its page.
[^second]: The second footnote.

## Callouts and quotes

> **Remember**
>
> A plain blockquote with a list:
>
> - Quoted item one
> - Quoted item two

::: callout
A neutral callout box.
:::

::: warning
Do not restart the service during business hours.
:::

::: tip
A tip directly after a warning stays a separate box.
:::

## Tables

| Item | Quantity | Price |
|------|---------:|------:|
| Widgets | 10 | $25.00 |
| Gadgets | 4 | $120.00 |
| Sprockets | 250 | $0.40 |

| Second table | Directly after the first |
|---|---|
| Adjacent tables | stay separate |

<!-- col-widths: 30, 70 -->
| | |
| --- | --- |
| Signed | Golden Fixture |
| Date | 7 October 2026 |

## Maths

The roots are $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$ for any quadratic.

$$
\sum_{i=1}^{n} i = \frac{n(n+1)}{2}
$$

<!-- pagebreak -->

# Breaks and sections

## After a page break

This heading starts a new page after an explicit page break.

<!-- sectionbreak: landscape -->

## Landscape section

| Quarter | North | South | East | West | Total |
|---|---:|---:|---:|---:|---:|
| Q1 | 120 | 98 | 143 | 87 | 448 |
| Q2 | 131 | 102 | 150 | 91 | 474 |

<!-- sectionbreak -->

## Back to portrait

The theme's original orientation is restored.
