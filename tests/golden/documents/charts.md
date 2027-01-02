---
title: Golden Charts
---
# Golden Charts

Vega-Lite charts need the `charts` extra (vl-convert). Without it the golden
suite skips this document.

```chart
data:
  values:
    - {month: Jan, revenue: 120, region: North}
    - {month: Feb, revenue: 135, region: North}
    - {month: Mar, revenue: 150, region: North}
    - {month: Jan, revenue: 90, region: South}
    - {month: Feb, revenue: 110, region: South}
    - {month: Mar, revenue: 105, region: South}
mark: {type: line, point: true}
encoding:
  x: {field: month, type: ordinal, sort: [Jan, Feb, Mar]}
  y: {field: revenue, type: quantitative}
  color: {field: region, type: nominal}
```

```chart
data:
  values:
    - {category: A, value: 28}
    - {category: B, value: 55}
    - {category: C, value: 43}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```
