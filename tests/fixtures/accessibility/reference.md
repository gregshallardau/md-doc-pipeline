---
title: Accessibility reference
author: Accessibility Fixture
date: 7 October 2026
lang: en-GB
outputs: [pdf, docx, pptx]
pdf_variant: pdf/ua-1
cover_page: true
cover_logo: logo.png
cover_bar_position: both
cover_stripe: true
page_header_bar: true
page_header_bar_logo: logo.png
section_bar: true
---

# Accessibility reference

The reference document for the accessibility checks (tests/test_accessibility.py):
built as PDF/UA-1 it must pass veraPDF, and its Word and PowerPoint copies must
give every picture a text alternative.

## Diagrams

<!-- alt: Order flow from cart to delivery -->
```mermaid
flowchart LR
  Cart --> Checkout --> Payment --> Delivery
```

```mermaid
pie title Revenue by region
  "North": 45
  "South": 30
  "West": 25
```

::: process
steps:
  - Plan
  - Build
  - Ship
:::

## Images and links

![Company logo](logo.png)

Read [the accessibility guide](https://www.w3.org/WAI/) for background.

## Tables

| Region | Revenue |
| --- | --- |
| North | 45 |
| South | 30 |

### A sub-section

> A quotation that spans a full sentence.

- One
- Two
