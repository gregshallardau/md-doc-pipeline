---
title: Vega-Lite chart stress test
---

# Vega-Lite chart stress test

Fenced `chart` blocks (Vega-Lite / Vega) across the catalogue, each with several variants: baseline,
edge cases (negatives, zeros, one point, many categories, long labels, big and tiny numbers, missing
values) and options (colour, stacking, sizing, axis titles). Reference a case by its number (for
example **V7**) when giving feedback.


# 1. Bars

## V1 · Bar, baseline

```chart
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```

## V2 · Bar, coloured by category, no legend

```chart
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal, sort: '-y'}
  y: {field: value, type: quantitative}
  color: {field: category, type: nominal, legend: null}
```

## V3 · Horizontal bar with value labels

```chart
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
layer:
  - mark: bar
  - mark: {type: text, align: left, dx: 3}
    encoding: {text: {field: value, type: quantitative}}
encoding:
  y: {field: category, type: nominal, sort: '-x'}
  x: {field: value, type: quantitative}
```

## V4 · Bar with negatives

```chart
data: {values: [{"q": "Q1", "profit": 40}, {"q": "Q2", "profit": -25}, {"q": "Q3", "profit": 15}, {"q": "Q4", "profit": -60}, {"q": "Q5", "profit": 30}]}
mark: bar
encoding:
  x: {field: q, type: ordinal}
  y: {field: profit, type: quantitative}
  color: {condition: {test: 'datum.profit < 0', value: '#dc2626'}, value: '#16a34a'}
```

## V5 · Long category labels (vertical)

```chart
data: {values: [{"topic": "Customer onboarding and activation", "issues": 18}, {"topic": "Billing, invoicing and collections", "issues": 27}, {"topic": "Platform reliability and uptime", "issues": 9}, {"topic": "Security, privacy and compliance", "issues": 14}, {"topic": "Mobile experience", "issues": 22}]}
mark: bar
encoding:
  x: {field: topic, type: nominal}
  y: {field: issues, type: quantitative}
```

## V6 · Long category labels (horizontal)

```chart
data: {values: [{"topic": "Customer onboarding and activation", "issues": 18}, {"topic": "Billing, invoicing and collections", "issues": 27}, {"topic": "Platform reliability and uptime", "issues": 9}, {"topic": "Security, privacy and compliance", "issues": 14}, {"topic": "Mobile experience", "issues": 22}]}
mark: bar
encoding:
  y: {field: topic, type: nominal}
  x: {field: issues, type: quantitative}
```

## V7 · Forty categories

```chart
data: {values: [{"item": "Item 01", "value": 47}, {"item": "Item 02", "value": 84}, {"item": "Item 03", "value": 31}, {"item": "Item 04", "value": 68}, {"item": "Item 05", "value": 15}, {"item": "Item 06", "value": 52}, {"item": "Item 07", "value": 89}, {"item": "Item 08", "value": 36}, {"item": "Item 09", "value": 73}, {"item": "Item 10", "value": 20}, {"item": "Item 11", "value": 57}, {"item": "Item 12", "value": 94}, {"item": "Item 13", "value": 41}, {"item": "Item 14", "value": 78}, {"item": "Item 15", "value": 25}, {"item": "Item 16", "value": 62}, {"item": "Item 17", "value": 99}, {"item": "Item 18", "value": 46}, {"item": "Item 19", "value": 83}, {"item": "Item 20", "value": 30}, {"item": "Item 21", "value": 67}, {"item": "Item 22", "value": 14}, {"item": "Item 23", "value": 51}, {"item": "Item 24", "value": 88}, {"item": "Item 25", "value": 35}, {"item": "Item 26", "value": 72}, {"item": "Item 27", "value": 19}, {"item": "Item 28", "value": 56}, {"item": "Item 29", "value": 93}, {"item": "Item 30", "value": 40}, {"item": "Item 31", "value": 77}, {"item": "Item 32", "value": 24}, {"item": "Item 33", "value": 61}, {"item": "Item 34", "value": 98}, {"item": "Item 35", "value": 45}, {"item": "Item 36", "value": 82}, {"item": "Item 37", "value": 29}, {"item": "Item 38", "value": 66}, {"item": "Item 39", "value": 13}, {"item": "Item 40", "value": 50}]}
mark: bar
encoding:
  x: {field: item, type: nominal}
  y: {field: value, type: quantitative}
```

## V8 · One bar

```chart
data: {values: [{k: Only, v: 42}]}
mark: bar
encoding:
  x: {field: k, type: nominal}
  y: {field: v, type: quantitative}
```

## V9 · Huge values

The last value is 1000x the others.

```chart
data: {values: [{"year": "2021", "revenue": 1250000}, {"year": "2022", "revenue": 3400000}, {"year": "2023", "revenue": 8900000}, {"year": "2024", "revenue": 15200000}, {"year": "2025", "revenue": 31750000000}]}
mark: bar
encoding:
  x: {field: year, type: ordinal}
  y: {field: revenue, type: quantitative, axis: {format: ',.0f'}}
```

## V10 · Grouped bar

```chart
data: {values: [{"region": "North", "year": "2023", "sales": 55}, {"region": "North", "year": "2024", "sales": 28}, {"region": "North", "year": "2025", "sales": 41}, {"region": "South", "year": "2023", "sales": 55}, {"region": "South", "year": "2024", "sales": 28}, {"region": "South", "year": "2025", "sales": 41}, {"region": "East", "year": "2023", "sales": 48}, {"region": "East", "year": "2024", "sales": 21}, {"region": "East", "year": "2025", "sales": 34}]}
mark: bar
encoding:
  x: {field: region, type: nominal}
  xOffset: {field: year}
  y: {field: sales, type: quantitative}
  color: {field: year, type: nominal}
```

## V11 · Stacked bar

```chart
data: {values: [{"region": "North", "year": "2023", "sales": 55}, {"region": "North", "year": "2024", "sales": 28}, {"region": "North", "year": "2025", "sales": 41}, {"region": "South", "year": "2023", "sales": 55}, {"region": "South", "year": "2024", "sales": 28}, {"region": "South", "year": "2025", "sales": 41}, {"region": "East", "year": "2023", "sales": 48}, {"region": "East", "year": "2024", "sales": 21}, {"region": "East", "year": "2025", "sales": 34}]}
mark: bar
encoding:
  x: {field: region, type: nominal}
  y: {field: sales, type: quantitative}
  color: {field: year, type: nominal}
```

## V12 · 100% stacked bar

```chart
data: {values: [{"region": "North", "year": "2023", "sales": 55}, {"region": "North", "year": "2024", "sales": 28}, {"region": "North", "year": "2025", "sales": 41}, {"region": "South", "year": "2023", "sales": 55}, {"region": "South", "year": "2024", "sales": 28}, {"region": "South", "year": "2025", "sales": 41}, {"region": "East", "year": "2023", "sales": 48}, {"region": "East", "year": "2024", "sales": 21}, {"region": "East", "year": "2025", "sales": 34}]}
mark: bar
encoding:
  x: {field: region, type: nominal}
  y: {field: sales, type: quantitative, stack: normalize, axis: {format: '%'}}
  color: {field: year, type: nominal}
```

## V13 · Wide and short (width 720, height 120)

```chart
width: 720
height: 120
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```

## V14 · Small (width 240, height 160)

```chart
width: 240
height: 160
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```

## V15 · Title, subtitle and axis titles

```chart
title: {text: A chart with a title, subtitle: and a subtitle underneath}
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal, title: The category axis}
  y: {field: value, type: quantitative, title: The value axis}
```

# 2. Lines and areas

## V16 · Line with points

```chart
data: {values: [{"month": "Jan", "revenue": 100, "cost": 80}, {"month": "Feb", "revenue": 123, "cost": 95}, {"month": "Mar", "revenue": 146, "cost": 110}, {"month": "Apr", "revenue": 127, "cost": 125}, {"month": "May", "revenue": 150, "cost": 104}, {"month": "Jun", "revenue": 173, "cost": 119}, {"month": "Jul", "revenue": 154, "cost": 134}, {"month": "Aug", "revenue": 177, "cost": 149}, {"month": "Sep", "revenue": 200, "cost": 128}, {"month": "Oct", "revenue": 181, "cost": 143}, {"month": "Nov", "revenue": 204, "cost": 158}, {"month": "Dec", "revenue": 227, "cost": 173}]}
mark: {type: line, point: true}
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: revenue, type: quantitative}
```

## V17 · Two lines, legend

```chart
data: {values: [{"month": "Jan", "series": "Revenue", "v": 100}, {"month": "Jan", "series": "Cost", "v": 80}, {"month": "Feb", "series": "Revenue", "v": 123}, {"month": "Feb", "series": "Cost", "v": 95}, {"month": "Mar", "series": "Revenue", "v": 146}, {"month": "Mar", "series": "Cost", "v": 110}, {"month": "Apr", "series": "Revenue", "v": 127}, {"month": "Apr", "series": "Cost", "v": 125}, {"month": "May", "series": "Revenue", "v": 150}, {"month": "May", "series": "Cost", "v": 104}, {"month": "Jun", "series": "Revenue", "v": 173}, {"month": "Jun", "series": "Cost", "v": 119}, {"month": "Jul", "series": "Revenue", "v": 154}, {"month": "Jul", "series": "Cost", "v": 134}, {"month": "Aug", "series": "Revenue", "v": 177}, {"month": "Aug", "series": "Cost", "v": 149}, {"month": "Sep", "series": "Revenue", "v": 200}, {"month": "Sep", "series": "Cost", "v": 128}, {"month": "Oct", "series": "Revenue", "v": 181}, {"month": "Oct", "series": "Cost", "v": 143}, {"month": "Nov", "series": "Revenue", "v": 204}, {"month": "Nov", "series": "Cost", "v": 158}, {"month": "Dec", "series": "Revenue", "v": 227}, {"month": "Dec", "series": "Cost", "v": 173}]}
mark: {type: line, point: true}
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: v, type: quantitative}
  color: {field: series, type: nominal}
```

## V18 · Area

```chart
data: {values: [{"month": "Jan", "revenue": 100, "cost": 80}, {"month": "Feb", "revenue": 123, "cost": 95}, {"month": "Mar", "revenue": 146, "cost": 110}, {"month": "Apr", "revenue": 127, "cost": 125}, {"month": "May", "revenue": 150, "cost": 104}, {"month": "Jun", "revenue": 173, "cost": 119}, {"month": "Jul", "revenue": 154, "cost": 134}, {"month": "Aug", "revenue": 177, "cost": 149}, {"month": "Sep", "revenue": 200, "cost": 128}, {"month": "Oct", "revenue": 181, "cost": 143}, {"month": "Nov", "revenue": 204, "cost": 158}, {"month": "Dec", "revenue": 227, "cost": 173}]}
mark: {type: area, line: true}
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: revenue, type: quantitative}
```

## V19 · Stacked area

```chart
data: {values: [{"month": "Jan", "series": "Revenue", "v": 100}, {"month": "Jan", "series": "Cost", "v": 80}, {"month": "Feb", "series": "Revenue", "v": 123}, {"month": "Feb", "series": "Cost", "v": 95}, {"month": "Mar", "series": "Revenue", "v": 146}, {"month": "Mar", "series": "Cost", "v": 110}, {"month": "Apr", "series": "Revenue", "v": 127}, {"month": "Apr", "series": "Cost", "v": 125}, {"month": "May", "series": "Revenue", "v": 150}, {"month": "May", "series": "Cost", "v": 104}, {"month": "Jun", "series": "Revenue", "v": 173}, {"month": "Jun", "series": "Cost", "v": 119}, {"month": "Jul", "series": "Revenue", "v": 154}, {"month": "Jul", "series": "Cost", "v": 134}, {"month": "Aug", "series": "Revenue", "v": 177}, {"month": "Aug", "series": "Cost", "v": 149}, {"month": "Sep", "series": "Revenue", "v": 200}, {"month": "Sep", "series": "Cost", "v": 128}, {"month": "Oct", "series": "Revenue", "v": 181}, {"month": "Oct", "series": "Cost", "v": 143}, {"month": "Nov", "series": "Revenue", "v": 204}, {"month": "Nov", "series": "Cost", "v": 158}, {"month": "Dec", "series": "Revenue", "v": 227}, {"month": "Dec", "series": "Cost", "v": 173}]}
mark: area
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: v, type: quantitative}
  color: {field: series, type: nominal}
```

## V20 · Step line

```chart
data: {values: [{"month": "Jan", "revenue": 100, "cost": 80}, {"month": "Feb", "revenue": 123, "cost": 95}, {"month": "Mar", "revenue": 146, "cost": 110}, {"month": "Apr", "revenue": 127, "cost": 125}, {"month": "May", "revenue": 150, "cost": 104}, {"month": "Jun", "revenue": 173, "cost": 119}, {"month": "Jul", "revenue": 154, "cost": 134}, {"month": "Aug", "revenue": 177, "cost": 149}, {"month": "Sep", "revenue": 200, "cost": 128}, {"month": "Oct", "revenue": 181, "cost": 143}, {"month": "Nov", "revenue": 204, "cost": 158}, {"month": "Dec", "revenue": 227, "cost": 173}]}
mark: {type: line, interpolate: step-after}
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: revenue, type: quantitative}
```

## V21 · Temporal x axis (24 dates)

```chart
data: {values: [{"date": "2026-01-01", "v": 58}, {"date": "2026-01-15", "v": 58}, {"date": "2026-02-01", "v": 63}, {"date": "2026-02-15", "v": 63}, {"date": "2026-03-01", "v": 68}, {"date": "2026-03-15", "v": 68}, {"date": "2026-04-01", "v": 73}, {"date": "2026-04-15", "v": 73}, {"date": "2026-05-01", "v": 78}, {"date": "2026-05-15", "v": 78}, {"date": "2026-06-01", "v": 83}, {"date": "2026-06-15", "v": 83}, {"date": "2026-07-01", "v": 88}, {"date": "2026-07-15", "v": 88}, {"date": "2026-08-01", "v": 93}, {"date": "2026-08-15", "v": 93}, {"date": "2026-09-01", "v": 98}, {"date": "2026-09-15", "v": 98}, {"date": "2026-10-01", "v": 103}, {"date": "2026-10-15", "v": 103}, {"date": "2026-11-01", "v": 108}, {"date": "2026-11-15", "v": 108}, {"date": "2026-12-01", "v": 113}, {"date": "2026-12-15", "v": 113}]}
mark: line
encoding:
  x: {field: date, type: temporal}
  y: {field: v, type: quantitative}
```

## V22 · Line with missing values

```chart
data: {values: [{x: 1, y: 3}, {x: 2, y: 5}, {x: 3, y: null}, {x: 4, y: 6}, {x: 5, y: 2}]}
mark: {type: line, point: true}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
```

## V23 · Line crossing zero

```chart
data: {values: [{"x": 0, "y": -5}, {"x": 1, "y": 2}, {"x": 2, "y": -2}, {"x": 3, "y": 5}, {"x": 4, "y": 1}, {"x": 5, "y": -3}, {"x": 6, "y": 4}, {"x": 7, "y": 0}, {"x": 8, "y": -4}, {"x": 9, "y": 3}, {"x": 10, "y": -1}, {"x": 11, "y": -5}, {"x": 12, "y": 2}, {"x": 13, "y": -2}, {"x": 14, "y": 5}]}
mark: {type: line, point: true}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
```

## V24 · Sparkline-sized (width 200, height 40, no axes)

```chart
width: 200
height: 40
data: {values: [{"month": "Jan", "revenue": 100, "cost": 80}, {"month": "Feb", "revenue": 123, "cost": 95}, {"month": "Mar", "revenue": 146, "cost": 110}, {"month": "Apr", "revenue": 127, "cost": 125}, {"month": "May", "revenue": 150, "cost": 104}, {"month": "Jun", "revenue": 173, "cost": 119}, {"month": "Jul", "revenue": 154, "cost": 134}, {"month": "Aug", "revenue": 177, "cost": 149}, {"month": "Sep", "revenue": 200, "cost": 128}, {"month": "Oct", "revenue": 181, "cost": 143}, {"month": "Nov", "revenue": 204, "cost": 158}, {"month": "Dec", "revenue": 227, "cost": 173}]}
mark: line
encoding:
  x: {field: month, type: ordinal, axis: null, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
  y: {field: revenue, type: quantitative, axis: null}
```

# 3. Parts of a whole

## V25 · Pie

```chart
data: {values: [{"region": "North", "share": 42}, {"region": "South", "share": 23}, {"region": "East", "share": 18}, {"region": "West", "share": 11}, {"region": "Other", "share": 6}]}
mark: arc
encoding:
  theta: {field: share, type: quantitative, stack: true}
  color: {field: region, type: nominal}
```

## V26 · Donut

```chart
data: {values: [{"region": "North", "share": 42}, {"region": "South", "share": 23}, {"region": "East", "share": 18}, {"region": "West", "share": 11}, {"region": "Other", "share": 6}]}
mark: {type: arc, innerRadius: 60}
encoding:
  theta: {field: share, type: quantitative, stack: true}
  color: {field: region, type: nominal}
```

## V27 · Pie, tiny slices

```chart
data: {values: [{"k": "Main", "v": 940}, {"k": "A", "v": 22}, {"k": "B", "v": 14}, {"k": "C", "v": 9}, {"k": "D", "v": 6}, {"k": "E", "v": 4}, {"k": "F", "v": 2}, {"k": "G", "v": 1}]}
mark: arc
encoding:
  theta: {field: v, type: quantitative, stack: true}
  color: {field: k, type: nominal}
```

## V28 · Pie, 14 slices

```chart
data: {values: [{"k": "Category A", "v": 15}, {"k": "Category B", "v": 14}, {"k": "Category C", "v": 13}, {"k": "Category D", "v": 12}, {"k": "Category E", "v": 11}, {"k": "Category F", "v": 10}, {"k": "Category G", "v": 9}, {"k": "Category H", "v": 8}, {"k": "Category I", "v": 7}, {"k": "Category J", "v": 6}, {"k": "Category K", "v": 5}, {"k": "Category L", "v": 4}, {"k": "Category M", "v": 3}, {"k": "Category N", "v": 2}]}
mark: arc
encoding:
  theta: {field: v, type: quantitative, stack: true}
  color: {field: k, type: nominal}
```

# 4. Distributions

## V29 · Histogram

```chart
data: {values: [{"v": 51.1}, {"v": 65.0}, {"v": 38.8}, {"v": 61.9}, {"v": 46.9}, {"v": 46.9}, {"v": 72.8}, {"v": 51.9}, {"v": 49.5}, {"v": 58.8}, {"v": 63.5}, {"v": 49.6}, {"v": 57.1}, {"v": 38.3}, {"v": 45.6}, {"v": 44.7}, {"v": 34.0}, {"v": 31.9}, {"v": 30.5}, {"v": 47.1}, {"v": 47.9}, {"v": 46.2}, {"v": 50.8}, {"v": 34.0}, {"v": 49.0}, {"v": 52.9}, {"v": 59.0}, {"v": 39.8}, {"v": 45.2}, {"v": 25.8}, {"v": 44.0}, {"v": 23.6}, {"v": 33.0}, {"v": 63.2}, {"v": 23.6}, {"v": 59.6}, {"v": 53.9}, {"v": 46.3}, {"v": 55.5}, {"v": 56.3}, {"v": 62.5}, {"v": 47.2}, {"v": 42.9}, {"v": 42.7}, {"v": 38.2}, {"v": 49.5}, {"v": 40.6}, {"v": 62.8}, {"v": 27.6}, {"v": 36.9}, {"v": 38.6}, {"v": 24.9}, {"v": 72.8}, {"v": 21.1}, {"v": 46.6}, {"v": 43.7}, {"v": 69.9}, {"v": 26.2}, {"v": 62.9}, {"v": 41.2}, {"v": 48.1}, {"v": 41.9}, {"v": 57.7}, {"v": 36.3}, {"v": 49.1}, {"v": 54.2}, {"v": 72.1}, {"v": 21.1}, {"v": 68.3}, {"v": 61.4}, {"v": 44.2}, {"v": 53.7}, {"v": 44.4}, {"v": 69.8}, {"v": 52.5}, {"v": 47.4}, {"v": 47.3}, {"v": 47.6}, {"v": 47.9}, {"v": 39.5}, {"v": 74.7}, {"v": 27.1}, {"v": 6.7}, {"v": 48.5}, {"v": 48.2}, {"v": 54.5}, {"v": 47.5}, {"v": 48.2}, {"v": 54.0}, {"v": 61.6}, {"v": 44.6}, {"v": 45.5}, {"v": 73.3}, {"v": 56.4}, {"v": 38.2}, {"v": 77.9}, {"v": 59.3}, {"v": 42.9}, {"v": 35.9}, {"v": 53.6}, {"v": 40.0}, {"v": 37.3}, {"v": 34.4}, {"v": 43.9}, {"v": 63.3}, {"v": 44.8}, {"v": 32.6}, {"v": 58.0}, {"v": 50.8}, {"v": 60.1}, {"v": 64.4}, {"v": 48.0}, {"v": 48.3}, {"v": 49.5}, {"v": 36.4}, {"v": 58.0}, {"v": 66.5}, {"v": 52.1}, {"v": 47.2}, {"v": 46.9}]}
mark: bar
encoding:
  x: {field: v, bin: {maxbins: 15}, type: quantitative}
  y: {aggregate: count}
```

## V30 · Box plot

```chart
data: {values: [{"group": "A", "v": 33.0}, {"group": "A", "v": 32.8}, {"group": "A", "v": 36.4}, {"group": "A", "v": 32.4}, {"group": "A", "v": 36.1}, {"group": "A", "v": 25.8}, {"group": "A", "v": 43.2}, {"group": "A", "v": 40.4}, {"group": "A", "v": 29.6}, {"group": "A", "v": 19.3}, {"group": "A", "v": 39.9}, {"group": "A", "v": 49.9}, {"group": "A", "v": 33.4}, {"group": "A", "v": 35.7}, {"group": "A", "v": 34.9}, {"group": "A", "v": 45.9}, {"group": "A", "v": 31.8}, {"group": "A", "v": 48.9}, {"group": "A", "v": 37.3}, {"group": "A", "v": 48.3}, {"group": "A", "v": 40.3}, {"group": "A", "v": 37.9}, {"group": "A", "v": 26.7}, {"group": "A", "v": 33.8}, {"group": "A", "v": 37.6}, {"group": "B", "v": 60.9}, {"group": "B", "v": 57.2}, {"group": "B", "v": 48.7}, {"group": "B", "v": 58.7}, {"group": "B", "v": 63.9}, {"group": "B", "v": 53.7}, {"group": "B", "v": 51.0}, {"group": "B", "v": 51.5}, {"group": "B", "v": 62.3}, {"group": "B", "v": 59.8}, {"group": "B", "v": 46.6}, {"group": "B", "v": 58.4}, {"group": "B", "v": 50.7}, {"group": "B", "v": 48.2}, {"group": "B", "v": 66.2}, {"group": "B", "v": 62.4}, {"group": "B", "v": 48.5}, {"group": "B", "v": 55.7}, {"group": "B", "v": 59.5}, {"group": "B", "v": 49.2}, {"group": "B", "v": 53.9}, {"group": "B", "v": 61.0}, {"group": "B", "v": 38.9}, {"group": "B", "v": 57.9}, {"group": "B", "v": 61.6}, {"group": "C", "v": 54.5}, {"group": "C", "v": 37.9}, {"group": "C", "v": 52.9}, {"group": "C", "v": 42.2}, {"group": "C", "v": 55.1}, {"group": "C", "v": 55.4}, {"group": "C", "v": 51.9}, {"group": "C", "v": 43.1}, {"group": "C", "v": 44.7}, {"group": "C", "v": 57.7}, {"group": "C", "v": 41.9}, {"group": "C", "v": 54.5}, {"group": "C", "v": 54.6}, {"group": "C", "v": 47.5}, {"group": "C", "v": 71.6}, {"group": "C", "v": 50.6}, {"group": "C", "v": 69.3}, {"group": "C", "v": 31.9}, {"group": "C", "v": 29.8}, {"group": "C", "v": 58.8}, {"group": "C", "v": 55.7}, {"group": "C", "v": 47.2}, {"group": "C", "v": 49.5}, {"group": "C", "v": 32.9}, {"group": "C", "v": 44.3}]}
mark: boxplot
encoding:
  x: {field: group, type: nominal}
  y: {field: v, type: quantitative}
```

## V31 · Strip plot

```chart
data: {values: [{"group": "A", "v": 33.0}, {"group": "A", "v": 32.8}, {"group": "A", "v": 36.4}, {"group": "A", "v": 32.4}, {"group": "A", "v": 36.1}, {"group": "A", "v": 25.8}, {"group": "A", "v": 43.2}, {"group": "A", "v": 40.4}, {"group": "A", "v": 29.6}, {"group": "A", "v": 19.3}, {"group": "A", "v": 39.9}, {"group": "A", "v": 49.9}, {"group": "A", "v": 33.4}, {"group": "A", "v": 35.7}, {"group": "A", "v": 34.9}, {"group": "A", "v": 45.9}, {"group": "A", "v": 31.8}, {"group": "A", "v": 48.9}, {"group": "A", "v": 37.3}, {"group": "A", "v": 48.3}, {"group": "A", "v": 40.3}, {"group": "A", "v": 37.9}, {"group": "A", "v": 26.7}, {"group": "A", "v": 33.8}, {"group": "A", "v": 37.6}, {"group": "B", "v": 60.9}, {"group": "B", "v": 57.2}, {"group": "B", "v": 48.7}, {"group": "B", "v": 58.7}, {"group": "B", "v": 63.9}, {"group": "B", "v": 53.7}, {"group": "B", "v": 51.0}, {"group": "B", "v": 51.5}, {"group": "B", "v": 62.3}, {"group": "B", "v": 59.8}, {"group": "B", "v": 46.6}, {"group": "B", "v": 58.4}, {"group": "B", "v": 50.7}, {"group": "B", "v": 48.2}, {"group": "B", "v": 66.2}, {"group": "B", "v": 62.4}, {"group": "B", "v": 48.5}, {"group": "B", "v": 55.7}, {"group": "B", "v": 59.5}, {"group": "B", "v": 49.2}, {"group": "B", "v": 53.9}, {"group": "B", "v": 61.0}, {"group": "B", "v": 38.9}, {"group": "B", "v": 57.9}, {"group": "B", "v": 61.6}, {"group": "C", "v": 54.5}, {"group": "C", "v": 37.9}, {"group": "C", "v": 52.9}, {"group": "C", "v": 42.2}, {"group": "C", "v": 55.1}, {"group": "C", "v": 55.4}, {"group": "C", "v": 51.9}, {"group": "C", "v": 43.1}, {"group": "C", "v": 44.7}, {"group": "C", "v": 57.7}, {"group": "C", "v": 41.9}, {"group": "C", "v": 54.5}, {"group": "C", "v": 54.6}, {"group": "C", "v": 47.5}, {"group": "C", "v": 71.6}, {"group": "C", "v": 50.6}, {"group": "C", "v": 69.3}, {"group": "C", "v": 31.9}, {"group": "C", "v": 29.8}, {"group": "C", "v": 58.8}, {"group": "C", "v": 55.7}, {"group": "C", "v": 47.2}, {"group": "C", "v": 49.5}, {"group": "C", "v": 32.9}, {"group": "C", "v": 44.3}]}
mark: tick
encoding:
  y: {field: group, type: nominal}
  x: {field: v, type: quantitative}
```

## V32 · Density

```chart
data: {values: [{"v": 51.1}, {"v": 65.0}, {"v": 38.8}, {"v": 61.9}, {"v": 46.9}, {"v": 46.9}, {"v": 72.8}, {"v": 51.9}, {"v": 49.5}, {"v": 58.8}, {"v": 63.5}, {"v": 49.6}, {"v": 57.1}, {"v": 38.3}, {"v": 45.6}, {"v": 44.7}, {"v": 34.0}, {"v": 31.9}, {"v": 30.5}, {"v": 47.1}, {"v": 47.9}, {"v": 46.2}, {"v": 50.8}, {"v": 34.0}, {"v": 49.0}, {"v": 52.9}, {"v": 59.0}, {"v": 39.8}, {"v": 45.2}, {"v": 25.8}, {"v": 44.0}, {"v": 23.6}, {"v": 33.0}, {"v": 63.2}, {"v": 23.6}, {"v": 59.6}, {"v": 53.9}, {"v": 46.3}, {"v": 55.5}, {"v": 56.3}, {"v": 62.5}, {"v": 47.2}, {"v": 42.9}, {"v": 42.7}, {"v": 38.2}, {"v": 49.5}, {"v": 40.6}, {"v": 62.8}, {"v": 27.6}, {"v": 36.9}, {"v": 38.6}, {"v": 24.9}, {"v": 72.8}, {"v": 21.1}, {"v": 46.6}, {"v": 43.7}, {"v": 69.9}, {"v": 26.2}, {"v": 62.9}, {"v": 41.2}, {"v": 48.1}, {"v": 41.9}, {"v": 57.7}, {"v": 36.3}, {"v": 49.1}, {"v": 54.2}, {"v": 72.1}, {"v": 21.1}, {"v": 68.3}, {"v": 61.4}, {"v": 44.2}, {"v": 53.7}, {"v": 44.4}, {"v": 69.8}, {"v": 52.5}, {"v": 47.4}, {"v": 47.3}, {"v": 47.6}, {"v": 47.9}, {"v": 39.5}, {"v": 74.7}, {"v": 27.1}, {"v": 6.7}, {"v": 48.5}, {"v": 48.2}, {"v": 54.5}, {"v": 47.5}, {"v": 48.2}, {"v": 54.0}, {"v": 61.6}, {"v": 44.6}, {"v": 45.5}, {"v": 73.3}, {"v": 56.4}, {"v": 38.2}, {"v": 77.9}, {"v": 59.3}, {"v": 42.9}, {"v": 35.9}, {"v": 53.6}, {"v": 40.0}, {"v": 37.3}, {"v": 34.4}, {"v": 43.9}, {"v": 63.3}, {"v": 44.8}, {"v": 32.6}, {"v": 58.0}, {"v": 50.8}, {"v": 60.1}, {"v": 64.4}, {"v": 48.0}, {"v": 48.3}, {"v": 49.5}, {"v": 36.4}, {"v": 58.0}, {"v": 66.5}, {"v": 52.1}, {"v": 47.2}, {"v": 46.9}]}
transform:
  - density: v
    bandwidth: 4
mark: area
encoding:
  x: {field: value, type: quantitative}
  y: {field: density, type: quantitative}
```

# 5. Relationships

## V33 · Scatter

```chart
data: {values: [{"x": 28.9, "y": 4.9, "s": 11, "g": "A"}, {"x": 86.2, "y": 65.0, "s": 19, "g": "B"}, {"x": 12.0, "y": 19.9, "s": 8, "g": "A"}, {"x": 3.5, "y": 20.2, "s": 17, "g": "A"}, {"x": 89.7, "y": 46.5, "s": 14, "g": "C"}, {"x": 4.9, "y": 11.6, "s": 16, "g": "C"}, {"x": 12.1, "y": -4.7, "s": 17, "g": "B"}, {"x": 23.9, "y": 10.2, "s": 1, "g": "C"}, {"x": 53.7, "y": 36.3, "s": 2, "g": "C"}, {"x": 11.4, "y": 0.7, "s": 5, "g": "B"}, {"x": 97.2, "y": 71.8, "s": 18, "g": "B"}, {"x": 81.2, "y": 55.9, "s": 2, "g": "B"}, {"x": 22.1, "y": -4.4, "s": 4, "g": "C"}, {"x": 88.8, "y": 44.6, "s": 4, "g": "A"}, {"x": 23.9, "y": 15.8, "s": 9, "g": "A"}, {"x": 82.3, "y": 38.1, "s": 1, "g": "B"}, {"x": 62.9, "y": 47.2, "s": 13, "g": "A"}, {"x": 75.6, "y": 29.2, "s": 8, "g": "B"}, {"x": 61.8, "y": 30.2, "s": 17, "g": "B"}, {"x": 5.1, "y": -12.7, "s": 11, "g": "A"}, {"x": 85.7, "y": 67.0, "s": 5, "g": "A"}, {"x": 12.5, "y": -5.3, "s": 3, "g": "B"}, {"x": 97.5, "y": 78.2, "s": 3, "g": "C"}, {"x": 50.2, "y": 36.0, "s": 11, "g": "A"}, {"x": 31.5, "y": 19.8, "s": 12, "g": "B"}, {"x": 64.7, "y": 20.4, "s": 19, "g": "B"}, {"x": 36.1, "y": 23.8, "s": 7, "g": "B"}, {"x": 42.9, "y": 23.6, "s": 5, "g": "C"}, {"x": 0.3, "y": 10.1, "s": 13, "g": "A"}, {"x": 56.7, "y": 68.0, "s": 2, "g": "B"}, {"x": 46.1, "y": 48.9, "s": 18, "g": "B"}, {"x": 63.7, "y": 24.7, "s": 2, "g": "C"}, {"x": 88.7, "y": 47.5, "s": 2, "g": "B"}, {"x": 62.7, "y": 38.7, "s": 11, "g": "B"}, {"x": 95.0, "y": 72.2, "s": 14, "g": "B"}, {"x": 1.8, "y": 13.4, "s": 7, "g": "C"}, {"x": 27.0, "y": 25.1, "s": 19, "g": "A"}, {"x": 80.3, "y": 25.2, "s": 8, "g": "B"}, {"x": 13.0, "y": 0.3, "s": 1, "g": "B"}, {"x": 37.4, "y": 24.5, "s": 18, "g": "B"}]}
mark: point
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
```

## V34 · Scatter, coloured groups

```chart
data: {values: [{"x": 28.9, "y": 4.9, "s": 11, "g": "A"}, {"x": 86.2, "y": 65.0, "s": 19, "g": "B"}, {"x": 12.0, "y": 19.9, "s": 8, "g": "A"}, {"x": 3.5, "y": 20.2, "s": 17, "g": "A"}, {"x": 89.7, "y": 46.5, "s": 14, "g": "C"}, {"x": 4.9, "y": 11.6, "s": 16, "g": "C"}, {"x": 12.1, "y": -4.7, "s": 17, "g": "B"}, {"x": 23.9, "y": 10.2, "s": 1, "g": "C"}, {"x": 53.7, "y": 36.3, "s": 2, "g": "C"}, {"x": 11.4, "y": 0.7, "s": 5, "g": "B"}, {"x": 97.2, "y": 71.8, "s": 18, "g": "B"}, {"x": 81.2, "y": 55.9, "s": 2, "g": "B"}, {"x": 22.1, "y": -4.4, "s": 4, "g": "C"}, {"x": 88.8, "y": 44.6, "s": 4, "g": "A"}, {"x": 23.9, "y": 15.8, "s": 9, "g": "A"}, {"x": 82.3, "y": 38.1, "s": 1, "g": "B"}, {"x": 62.9, "y": 47.2, "s": 13, "g": "A"}, {"x": 75.6, "y": 29.2, "s": 8, "g": "B"}, {"x": 61.8, "y": 30.2, "s": 17, "g": "B"}, {"x": 5.1, "y": -12.7, "s": 11, "g": "A"}, {"x": 85.7, "y": 67.0, "s": 5, "g": "A"}, {"x": 12.5, "y": -5.3, "s": 3, "g": "B"}, {"x": 97.5, "y": 78.2, "s": 3, "g": "C"}, {"x": 50.2, "y": 36.0, "s": 11, "g": "A"}, {"x": 31.5, "y": 19.8, "s": 12, "g": "B"}, {"x": 64.7, "y": 20.4, "s": 19, "g": "B"}, {"x": 36.1, "y": 23.8, "s": 7, "g": "B"}, {"x": 42.9, "y": 23.6, "s": 5, "g": "C"}, {"x": 0.3, "y": 10.1, "s": 13, "g": "A"}, {"x": 56.7, "y": 68.0, "s": 2, "g": "B"}, {"x": 46.1, "y": 48.9, "s": 18, "g": "B"}, {"x": 63.7, "y": 24.7, "s": 2, "g": "C"}, {"x": 88.7, "y": 47.5, "s": 2, "g": "B"}, {"x": 62.7, "y": 38.7, "s": 11, "g": "B"}, {"x": 95.0, "y": 72.2, "s": 14, "g": "B"}, {"x": 1.8, "y": 13.4, "s": 7, "g": "C"}, {"x": 27.0, "y": 25.1, "s": 19, "g": "A"}, {"x": 80.3, "y": 25.2, "s": 8, "g": "B"}, {"x": 13.0, "y": 0.3, "s": 1, "g": "B"}, {"x": 37.4, "y": 24.5, "s": 18, "g": "B"}]}
mark: {type: point, filled: true}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
  color: {field: g, type: nominal}
```

## V35 · Bubble

```chart
data: {values: [{"x": 28.9, "y": 4.9, "s": 11, "g": "A"}, {"x": 86.2, "y": 65.0, "s": 19, "g": "B"}, {"x": 12.0, "y": 19.9, "s": 8, "g": "A"}, {"x": 3.5, "y": 20.2, "s": 17, "g": "A"}, {"x": 89.7, "y": 46.5, "s": 14, "g": "C"}, {"x": 4.9, "y": 11.6, "s": 16, "g": "C"}, {"x": 12.1, "y": -4.7, "s": 17, "g": "B"}, {"x": 23.9, "y": 10.2, "s": 1, "g": "C"}, {"x": 53.7, "y": 36.3, "s": 2, "g": "C"}, {"x": 11.4, "y": 0.7, "s": 5, "g": "B"}, {"x": 97.2, "y": 71.8, "s": 18, "g": "B"}, {"x": 81.2, "y": 55.9, "s": 2, "g": "B"}, {"x": 22.1, "y": -4.4, "s": 4, "g": "C"}, {"x": 88.8, "y": 44.6, "s": 4, "g": "A"}, {"x": 23.9, "y": 15.8, "s": 9, "g": "A"}, {"x": 82.3, "y": 38.1, "s": 1, "g": "B"}, {"x": 62.9, "y": 47.2, "s": 13, "g": "A"}, {"x": 75.6, "y": 29.2, "s": 8, "g": "B"}, {"x": 61.8, "y": 30.2, "s": 17, "g": "B"}, {"x": 5.1, "y": -12.7, "s": 11, "g": "A"}, {"x": 85.7, "y": 67.0, "s": 5, "g": "A"}, {"x": 12.5, "y": -5.3, "s": 3, "g": "B"}, {"x": 97.5, "y": 78.2, "s": 3, "g": "C"}, {"x": 50.2, "y": 36.0, "s": 11, "g": "A"}, {"x": 31.5, "y": 19.8, "s": 12, "g": "B"}, {"x": 64.7, "y": 20.4, "s": 19, "g": "B"}, {"x": 36.1, "y": 23.8, "s": 7, "g": "B"}, {"x": 42.9, "y": 23.6, "s": 5, "g": "C"}, {"x": 0.3, "y": 10.1, "s": 13, "g": "A"}, {"x": 56.7, "y": 68.0, "s": 2, "g": "B"}, {"x": 46.1, "y": 48.9, "s": 18, "g": "B"}, {"x": 63.7, "y": 24.7, "s": 2, "g": "C"}, {"x": 88.7, "y": 47.5, "s": 2, "g": "B"}, {"x": 62.7, "y": 38.7, "s": 11, "g": "B"}, {"x": 95.0, "y": 72.2, "s": 14, "g": "B"}, {"x": 1.8, "y": 13.4, "s": 7, "g": "C"}, {"x": 27.0, "y": 25.1, "s": 19, "g": "A"}, {"x": 80.3, "y": 25.2, "s": 8, "g": "B"}, {"x": 13.0, "y": 0.3, "s": 1, "g": "B"}, {"x": 37.4, "y": 24.5, "s": 18, "g": "B"}]}
mark: {type: circle, opacity: 0.6}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
  size: {field: s, type: quantitative}
  color: {field: g, type: nominal}
```

## V36 · Scatter with regression line

```chart
data: {values: [{"x": 28.9, "y": 4.9, "s": 11, "g": "A"}, {"x": 86.2, "y": 65.0, "s": 19, "g": "B"}, {"x": 12.0, "y": 19.9, "s": 8, "g": "A"}, {"x": 3.5, "y": 20.2, "s": 17, "g": "A"}, {"x": 89.7, "y": 46.5, "s": 14, "g": "C"}, {"x": 4.9, "y": 11.6, "s": 16, "g": "C"}, {"x": 12.1, "y": -4.7, "s": 17, "g": "B"}, {"x": 23.9, "y": 10.2, "s": 1, "g": "C"}, {"x": 53.7, "y": 36.3, "s": 2, "g": "C"}, {"x": 11.4, "y": 0.7, "s": 5, "g": "B"}, {"x": 97.2, "y": 71.8, "s": 18, "g": "B"}, {"x": 81.2, "y": 55.9, "s": 2, "g": "B"}, {"x": 22.1, "y": -4.4, "s": 4, "g": "C"}, {"x": 88.8, "y": 44.6, "s": 4, "g": "A"}, {"x": 23.9, "y": 15.8, "s": 9, "g": "A"}, {"x": 82.3, "y": 38.1, "s": 1, "g": "B"}, {"x": 62.9, "y": 47.2, "s": 13, "g": "A"}, {"x": 75.6, "y": 29.2, "s": 8, "g": "B"}, {"x": 61.8, "y": 30.2, "s": 17, "g": "B"}, {"x": 5.1, "y": -12.7, "s": 11, "g": "A"}, {"x": 85.7, "y": 67.0, "s": 5, "g": "A"}, {"x": 12.5, "y": -5.3, "s": 3, "g": "B"}, {"x": 97.5, "y": 78.2, "s": 3, "g": "C"}, {"x": 50.2, "y": 36.0, "s": 11, "g": "A"}, {"x": 31.5, "y": 19.8, "s": 12, "g": "B"}, {"x": 64.7, "y": 20.4, "s": 19, "g": "B"}, {"x": 36.1, "y": 23.8, "s": 7, "g": "B"}, {"x": 42.9, "y": 23.6, "s": 5, "g": "C"}, {"x": 0.3, "y": 10.1, "s": 13, "g": "A"}, {"x": 56.7, "y": 68.0, "s": 2, "g": "B"}, {"x": 46.1, "y": 48.9, "s": 18, "g": "B"}, {"x": 63.7, "y": 24.7, "s": 2, "g": "C"}, {"x": 88.7, "y": 47.5, "s": 2, "g": "B"}, {"x": 62.7, "y": 38.7, "s": 11, "g": "B"}, {"x": 95.0, "y": 72.2, "s": 14, "g": "B"}, {"x": 1.8, "y": 13.4, "s": 7, "g": "C"}, {"x": 27.0, "y": 25.1, "s": 19, "g": "A"}, {"x": 80.3, "y": 25.2, "s": 8, "g": "B"}, {"x": 13.0, "y": 0.3, "s": 1, "g": "B"}, {"x": 37.4, "y": 24.5, "s": 18, "g": "B"}]}
layer:
  - mark: point
  - mark: line
    transform:
      - regression: y
        "on": x
    encoding:
      color: {value: '#dc2626'}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
```

## V36b · Same, with the key unquoted (`on:`)

YAML 1.1 reads a bare `on` as the boolean `true`, which Vega-Lite rejects. Expected: either it draws, or a clear warning.

```chart
data: {values: [{"x": 28.9, "y": 4.9, "s": 11, "g": "A"}, {"x": 86.2, "y": 65.0, "s": 19, "g": "B"}, {"x": 12.0, "y": 19.9, "s": 8, "g": "A"}, {"x": 3.5, "y": 20.2, "s": 17, "g": "A"}, {"x": 89.7, "y": 46.5, "s": 14, "g": "C"}, {"x": 4.9, "y": 11.6, "s": 16, "g": "C"}, {"x": 12.1, "y": -4.7, "s": 17, "g": "B"}, {"x": 23.9, "y": 10.2, "s": 1, "g": "C"}, {"x": 53.7, "y": 36.3, "s": 2, "g": "C"}, {"x": 11.4, "y": 0.7, "s": 5, "g": "B"}, {"x": 97.2, "y": 71.8, "s": 18, "g": "B"}, {"x": 81.2, "y": 55.9, "s": 2, "g": "B"}, {"x": 22.1, "y": -4.4, "s": 4, "g": "C"}, {"x": 88.8, "y": 44.6, "s": 4, "g": "A"}, {"x": 23.9, "y": 15.8, "s": 9, "g": "A"}, {"x": 82.3, "y": 38.1, "s": 1, "g": "B"}, {"x": 62.9, "y": 47.2, "s": 13, "g": "A"}, {"x": 75.6, "y": 29.2, "s": 8, "g": "B"}, {"x": 61.8, "y": 30.2, "s": 17, "g": "B"}, {"x": 5.1, "y": -12.7, "s": 11, "g": "A"}, {"x": 85.7, "y": 67.0, "s": 5, "g": "A"}, {"x": 12.5, "y": -5.3, "s": 3, "g": "B"}, {"x": 97.5, "y": 78.2, "s": 3, "g": "C"}, {"x": 50.2, "y": 36.0, "s": 11, "g": "A"}, {"x": 31.5, "y": 19.8, "s": 12, "g": "B"}, {"x": 64.7, "y": 20.4, "s": 19, "g": "B"}, {"x": 36.1, "y": 23.8, "s": 7, "g": "B"}, {"x": 42.9, "y": 23.6, "s": 5, "g": "C"}, {"x": 0.3, "y": 10.1, "s": 13, "g": "A"}, {"x": 56.7, "y": 68.0, "s": 2, "g": "B"}, {"x": 46.1, "y": 48.9, "s": 18, "g": "B"}, {"x": 63.7, "y": 24.7, "s": 2, "g": "C"}, {"x": 88.7, "y": 47.5, "s": 2, "g": "B"}, {"x": 62.7, "y": 38.7, "s": 11, "g": "B"}, {"x": 95.0, "y": 72.2, "s": 14, "g": "B"}, {"x": 1.8, "y": 13.4, "s": 7, "g": "C"}, {"x": 27.0, "y": 25.1, "s": 19, "g": "A"}, {"x": 80.3, "y": 25.2, "s": 8, "g": "B"}, {"x": 13.0, "y": 0.3, "s": 1, "g": "B"}, {"x": 37.4, "y": 24.5, "s": 18, "g": "B"}]}
layer:
  - mark: point
  - mark: line
    transform:
      - regression: y
        on: x
    encoding:
      color: {value: '#dc2626'}
encoding:
  x: {field: x, type: quantitative}
  y: {field: y, type: quantitative}
```

## V37 · Heatmap

```chart
data: {values: [{"row": "Mon", "col": "AM", "v": 0}, {"row": "Mon", "col": "Noon", "v": 3}, {"row": "Mon", "col": "PM", "v": 6}, {"row": "Mon", "col": "Eve", "v": 9}, {"row": "Tue", "col": "AM", "v": 5}, {"row": "Tue", "col": "Noon", "v": 8}, {"row": "Tue", "col": "PM", "v": 11}, {"row": "Tue", "col": "Eve", "v": 14}, {"row": "Wed", "col": "AM", "v": 10}, {"row": "Wed", "col": "Noon", "v": 13}, {"row": "Wed", "col": "PM", "v": 16}, {"row": "Wed", "col": "Eve", "v": 2}, {"row": "Thu", "col": "AM", "v": 15}, {"row": "Thu", "col": "Noon", "v": 1}, {"row": "Thu", "col": "PM", "v": 4}, {"row": "Thu", "col": "Eve", "v": 7}, {"row": "Fri", "col": "AM", "v": 3}, {"row": "Fri", "col": "Noon", "v": 6}, {"row": "Fri", "col": "PM", "v": 9}, {"row": "Fri", "col": "Eve", "v": 12}]}
mark: rect
encoding:
  x: {field: col, type: ordinal}
  y: {field: row, type: ordinal}
  color: {field: v, type: quantitative}
```

## V38 · Heatmap with cell labels

```chart
data: {values: [{"row": "Mon", "col": "AM", "v": 0}, {"row": "Mon", "col": "Noon", "v": 3}, {"row": "Mon", "col": "PM", "v": 6}, {"row": "Mon", "col": "Eve", "v": 9}, {"row": "Tue", "col": "AM", "v": 5}, {"row": "Tue", "col": "Noon", "v": 8}, {"row": "Tue", "col": "PM", "v": 11}, {"row": "Tue", "col": "Eve", "v": 14}, {"row": "Wed", "col": "AM", "v": 10}, {"row": "Wed", "col": "Noon", "v": 13}, {"row": "Wed", "col": "PM", "v": 16}, {"row": "Wed", "col": "Eve", "v": 2}, {"row": "Thu", "col": "AM", "v": 15}, {"row": "Thu", "col": "Noon", "v": 1}, {"row": "Thu", "col": "PM", "v": 4}, {"row": "Thu", "col": "Eve", "v": 7}, {"row": "Fri", "col": "AM", "v": 3}, {"row": "Fri", "col": "Noon", "v": 6}, {"row": "Fri", "col": "PM", "v": 9}, {"row": "Fri", "col": "Eve", "v": 12}]}
layer:
  - mark: rect
    encoding:
      color: {field: v, type: quantitative}
  - mark: text
    encoding:
      text: {field: v, type: quantitative}
encoding:
  x: {field: col, type: ordinal}
  y: {field: row, type: ordinal}
```

# 6. Layout and page-flow

## V39 · Faceted small multiples

```chart
data: {values: [{"month": "Jan", "series": "Revenue", "v": 100}, {"month": "Jan", "series": "Cost", "v": 80}, {"month": "Feb", "series": "Revenue", "v": 123}, {"month": "Feb", "series": "Cost", "v": 95}, {"month": "Mar", "series": "Revenue", "v": 146}, {"month": "Mar", "series": "Cost", "v": 110}, {"month": "Apr", "series": "Revenue", "v": 127}, {"month": "Apr", "series": "Cost", "v": 125}, {"month": "May", "series": "Revenue", "v": 150}, {"month": "May", "series": "Cost", "v": 104}, {"month": "Jun", "series": "Revenue", "v": 173}, {"month": "Jun", "series": "Cost", "v": 119}, {"month": "Jul", "series": "Revenue", "v": 154}, {"month": "Jul", "series": "Cost", "v": 134}, {"month": "Aug", "series": "Revenue", "v": 177}, {"month": "Aug", "series": "Cost", "v": 149}, {"month": "Sep", "series": "Revenue", "v": 200}, {"month": "Sep", "series": "Cost", "v": 128}, {"month": "Oct", "series": "Revenue", "v": 181}, {"month": "Oct", "series": "Cost", "v": 143}, {"month": "Nov", "series": "Revenue", "v": 204}, {"month": "Nov", "series": "Cost", "v": 158}, {"month": "Dec", "series": "Revenue", "v": 227}, {"month": "Dec", "series": "Cost", "v": 173}]}
mark: line
encoding:
  x: {field: month, type: ordinal, sort: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], axis: {labelAngle: -45}}
  y: {field: v, type: quantitative}
  facet: {field: series, type: nominal, columns: 2}
width: 220
height: 120
```

## V40 · Wider than the page (width 1200)

Does it shrink to the text column, or run off the page?

```chart
width: 1200
height: 200
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```

## V41 · Very tall (height 900)

Does it fit on one page or get cut off?

```chart
height: 900
data: {values: [{"category": "Alpha", "value": 42}, {"category": "Bravo", "value": 31}, {"category": "Charlie", "value": 58}, {"category": "Delta", "value": 19}, {"category": "Echo", "value": 47}]}
mark: bar
encoding:
  x: {field: category, type: nominal}
  y: {field: value, type: quantitative}
```

## V42 · Invalid spec (should warn and stay as a code block)

```chart
mark: nonsense-mark
encoding:
  x: {field: nope, type: wrong}
```

## V43 · Chart between paragraphs

A paragraph immediately before the chart.

```chart
data: {values: [{k: A, v: 3}, {k: B, v: 5}, {k: C, v: 2}]}
mark: bar
encoding:
  x: {field: k, type: nominal}
  y: {field: v, type: quantitative}
```

A paragraph immediately after the chart.
