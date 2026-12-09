# RF charts template, version 0 (test)

This folder holds the shared code that draws every web chart. A chart itself is only a
`spec.json` file under `charts/`; the template turns it into a chart in RF house style.

**Status:** a test version for the Route 3 trial, covering line charts only. It is not
production code. House style follows the `rf-charts` skill (`style-conventions.md`).

| File | What it does |
|---|---|
| `rf-charts.v0.js` | Draws the panels of a spec as SVG line charts, with labels and hover values |
| `rf-charts.v0.css` | Fonts, colours and layout of a chart page |
| `embed.js` | Loaded by a page that embeds a chart in an iframe, so the iframe fits its chart |

The version number is in the file names. A chart stays on the template version it was
approved on: a new version gets new file names, so an old chart cannot change unnoticed.

## The spec format (v0)

```json
{
  "id": "2026-autumn-budget-test-chart-1",
  "template": "v0",
  "title": "Narrative title, as published",
  "subtitle": "Factual subtitle, as published",
  "notes": "Notes, as published (without the word 'Notes:')",
  "source": "Source, as published (without the word 'Source:')",
  "description": "Two or three sentences for screen-reader users on what the chart shows",
  "provenance": { "workbook": "...", "sheet": "...", "cells": { }, "checked_by": "...", "checked_on": "..." },
  "categories": ["2025-26", "2026-27"],
  "panels": [
    {
      "title": "Panel title",
      "valAxis": { "min": 50, "max": 150, "step": 25,
                   "format": { "type": "gbp-bn", "dp": 1, "axisDp": 0 } },
      "series": [
        { "name": "Mar 2026 final", "colour": "rf-green", "line": "solid", "values": [132.7, 115.5] }
      ],
      "labels": [
        { "series": 0, "text": ["Mar 2026 final"], "x": 1.43, "y": 64, "align": "left" }
      ]
    }
  ]
}
```

- **Values are copied from the workbook cells at full precision**, not retyped or rounded.
  A missing value is `null`, and the line breaks there.
- **Colours are names**, never hex codes: `rf-blue`, `rf-red`, `rf-green`, `rf-paleblue`,
  `rf-orange`, `rf-purple`, `rf-grey`. OBR forecasts keep their house colours: the latest
  forecast red, the one before green, the one before that purple.
- **`line`** is `solid` or `dashed`. Markers are circles: filled on a solid line, white on a
  dashed one. Set `"markers": false` on a series to drop them.
- **Formats:** `gbp-bn` (£ billion, "£75bn") and `percent` (values held as fractions, as in
  Excel: 0.95 is "95%"). `dp` sets the decimals in the hover values and the data table;
  `axisDp` the decimals on the axis. Zero prints bare ("£0", "0%").
- **Labels** sit on the chart in the series colour. `x` is the position along the category
  axis, counted from 0 for the first category (so 1.5 is halfway between the second and third);
  `y` is in the units of the value axis. `align` is `left`, `centre` or `right`. A label that
  would run off the edge is pulled back inside.
- **Financial years** written "2025-26" are drawn over two lines ("2025-" above "26").
