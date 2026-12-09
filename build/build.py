#!/usr/bin/env python3
"""Build the RF chart site from the chart specs.

Run by GitHub Actions (.github/workflows/build.yml) on every pull request and every merge
into main. For each charts/<path>/spec.json it:
  1. checks the spec (required fields, colours, value counts, values inside the axis range);
  2. writes site/<path>/index.html, the chart page an iframe shows, with the data table
     built here so it works without JavaScript;
  3. writes site/<path>/data.csv and a copy of spec.json.
It also copies the template into site/assets/ and writes site/index.html (a list of charts
with their embed codes) and site/test-article/index.html (a page that embeds every chart).

If any spec fails a check, nothing is built and the run fails with the reasons.
Standard library only: no packages to install.

Usage: python3 build/build.py [--out site] [--base-url https://example.github.io/rf-charts-test]
"""
import argparse
import csv
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_FILES = {"v0": ["rf-charts.v0.js", "rf-charts.v0.css"]}
SHARED_FILES = ["embed.js"]
COLOURS = {"rf-blue", "rf-red", "rf-green", "rf-paleblue", "rf-orange", "rf-purple", "rf-grey"}
FORMATS = {"gbp-bn": "£bn", "percent": "%"}
REQUIRED = ["id", "template", "title", "subtitle", "notes", "source", "description",
            "provenance", "categories", "panels"]
FONT_CSS = ("https://fonts.googleapis.com/css2?family=Source+Sans+3:ital,wght@0,400;0,600;"
            "0,700;1,400&display=swap")

esc = html.escape


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def fmt(v, f, dp=None):
    """Format a value as the template does (rf-charts.v0.js, fmt). Zero prints bare."""
    if v is None:
        return "n/a"
    d = f.get("dp", 0) if dp is None else dp
    x = v * 100 if f["type"] == "percent" else v
    if abs(x) < 10 ** -d / 2:
        x = 0
    if x == 0:
        return {"gbp-bn": "£0", "percent": "0%"}.get(f["type"], "0")
    s = f"{abs(x):,.{d}f}"
    sign = "-" if x < 0 else ""
    if f["type"] == "gbp-bn":
        return f"{sign}£{s}bn"
    if f["type"] == "percent":
        return f"{sign}{s}%"
    return sign + s


# ---------------------------------------------------------------- checks

def check(spec, where):
    """Return a list of problems with one spec; an empty list means it passed."""
    errs = []

    def err(msg):
        errs.append(f"{where}: {msg}")

    if not isinstance(spec, dict):
        err("the file must hold one JSON object")
        return errs
    for k in REQUIRED:
        if k not in spec:
            err(f'missing "{k}"')
    if errs:
        return errs

    if not isinstance(spec["id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", spec["id"]):
        err('"id" must use only lower-case letters, digits and hyphens')
    if spec["template"] not in TEMPLATE_FILES:
        err(f'"template" is "{spec["template"]}"; this build knows {", ".join(TEMPLATE_FILES)}')
    for k in ("title", "subtitle", "notes", "source", "description"):
        if not isinstance(spec[k], str) or not spec[k].strip():
            err(f'"{k}" is empty')

    cats = spec["categories"]
    if not isinstance(cats, list) or not cats or not all(isinstance(c, str) for c in cats):
        err('"categories" must be a list of labels, such as "2025-26"')
        return errs
    n = len(cats)

    panels = spec["panels"]
    if not isinstance(panels, list) or not panels:
        err('"panels" must be a list with at least one panel')
        return errs

    for pi, p in enumerate(panels, 1):
        at = f"panel {pi}"
        if not isinstance(p, dict):
            err(f"{at} is not an object")
            continue
        if not isinstance(p.get("title"), str) or not p["title"].strip():
            err(f'{at} has no "title"')
        ax = p.get("valAxis") if isinstance(p.get("valAxis"), dict) else {}
        lo, hi, step = ax.get("min"), ax.get("max"), ax.get("step")
        if not (is_num(lo) and is_num(hi) and is_num(step) and lo < hi and step > 0):
            err(f'{at}: "valAxis" needs numbers "min" < "max" and a "step" above zero')
            continue
        f = ax.get("format") if isinstance(ax.get("format"), dict) else {}
        if f.get("type") not in FORMATS:
            err(f'{at}: "valAxis.format.type" must be one of {", ".join(FORMATS)}')
        series = p.get("series")
        if not isinstance(series, list) or not series:
            err(f'{at} has no "series"')
            continue
        for si, s in enumerate(series, 1):
            name = s.get("name") if isinstance(s, dict) else None
            sat = f'{at}, series {si} ("{name}")'
            if not isinstance(s, dict) or not isinstance(name, str) or not name.strip():
                err(f"{at}, series {si} has no name")
                continue
            if s.get("colour") not in COLOURS:
                err(f'{sat}: colour "{s.get("colour")}" is not one of {", ".join(sorted(COLOURS))}')
            if s.get("line", "solid") not in ("solid", "dashed"):
                err(f'{sat}: "line" must be "solid" or "dashed"')
            vals = s.get("values")
            if not isinstance(vals, list) or len(vals) != n:
                count = len(vals) if isinstance(vals, list) else 0
                err(f"{sat} has {count} values but there are {n} categories")
                continue
            for c, v in zip(cats, vals):
                if v is None:
                    continue
                if not is_num(v):
                    err(f"{sat}: the value for {c} is not a number: {v!r}")
                elif v < lo or v > hi:
                    err(f"{sat}: the value for {c} ({v}) is outside the axis range {lo} to {hi}")
        for li, lb in enumerate(p.get("labels", []), 1):
            lat = f"{at}, label {li}"
            if not isinstance(lb, dict):
                err(f"{lat} is not an object")
                continue
            si = lb.get("series")
            if not isinstance(si, int) or isinstance(si, bool) or not 0 <= si < len(series):
                err(f'{lat}: "series" must be the number of a series in this panel, counting from 0')
            text = lb.get("text")
            if not (isinstance(text, str) or (isinstance(text, list) and text and all(isinstance(t, str) for t in text))):
                err(f'{lat}: "text" must be a string or a list of lines')
            x, y = lb.get("x"), lb.get("y")
            if not is_num(x) or not 0 <= x <= n - 1:
                err(f'{lat}: "x" must be between 0 and {n - 1}')
            if not is_num(y) or not lo <= y <= hi:
                err(f'{lat}: "y" must be inside the axis range {lo} to {hi}')
            if lb.get("align", "centre") not in ("left", "centre", "right"):
                err(f'{lat}: "align" must be "left", "centre" or "right"')
    return errs


# ---------------------------------------------------------------- outputs

def data_tables(spec):
    """One HTML table per panel, built here so the numbers are there without JavaScript."""
    out = []
    for p in spec["panels"]:
        f = p["valAxis"]["format"]
        dp = f.get("dp", 1)
        head = "".join(f'<th scope="col">{esc(s["name"])}</th>' for s in p["series"])
        rows = []
        for i, c in enumerate(spec["categories"]):
            cells = "".join(f"<td>{esc(fmt(s['values'][i], f, dp))}</td>" for s in p["series"])
            rows.append(f'<tr><th scope="row">{esc(c)}</th>{cells}</tr>')
        out.append(
            f'<div class="rf-scroll"><table><caption>{esc(p["title"])}</caption>'
            f'<thead><tr><th scope="col">Year</th>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )
    return "\n".join(out)


def chart_page(spec, up):
    """The stand-alone chart page that an iframe shows. `up` is the path back to the site root."""
    t = spec["template"]
    # The spec goes into the page, so the chart draws without a second request.
    # "</" is escaped so the JSON can never close the script element early.
    spec_json = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{esc(spec["title"])} | RF chart test</title>
<link rel="stylesheet" href="{FONT_CSS}">
<link rel="stylesheet" href="{up}assets/rf-charts.{t}.css">
</head>
<body>
<figure class="rf-chart" id="chart" aria-describedby="rf-desc">
  <h1 class="rf-title">{esc(spec["title"])}</h1>
  <p class="rf-subtitle">{esc(spec["subtitle"])}</p>
  <p id="rf-desc" class="rf-visually-hidden">{esc(spec["description"])}</p>
  <div class="rf-panels"></div>
  <noscript><p>This chart needs JavaScript to draw. The data is in the table below.</p></noscript>
  <details class="rf-table">
    <summary>Show the data as a table</summary>
{data_tables(spec)}
  </details>
  <figcaption class="rf-notes">
    <p>Notes: {esc(spec["notes"])}</p>
    <p>Source: {esc(spec["source"])}</p>
    <p class="rf-downloads"><a href="data.csv" download>Download the data (CSV)</a></p>
  </figcaption>
</figure>
<script type="application/json" id="rf-spec">{spec_json}</script>
<script src="{up}assets/rf-charts.{t}.js"></script>
<script>
  RFCharts.render(document.getElementById("chart"),
                  JSON.parse(document.getElementById("rf-spec").textContent));
</script>
</body>
</html>
"""


def write_csv(spec, path):
    """The data download: one row per category, one column per series, at full precision."""
    header = ["Year"]
    columns = []
    for p in spec["panels"]:
        f = p["valAxis"]["format"]
        unit = FORMATS[f["type"]]
        for s in p["series"]:
            header.append(f'{p["title"]}: {s["name"]} ({unit})')
            columns.append((s["values"], f["type"]))
    # utf-8-sig so that Excel shows the £ sign correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for i, c in enumerate(spec["categories"]):
            row = [c]
            for vals, kind in columns:
                v = vals[i]
                if v is None:
                    row.append("")
                else:
                    row.append(round(v * 100, 10) if kind == "percent" else v)
            w.writerow(row)


def embed_code(spec, url, base):
    return (
        f'<iframe src="{esc(url)}" title="{esc(spec["title"])}" data-rf-chart="{esc(spec["id"])}"\n'
        f'  width="100%" height="640" loading="lazy" style="border:0; display:block;"></iframe>\n'
        f'<script src="{esc(base)}/assets/embed.js" async></script>'
    )


def simple_page(title, body):
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{esc(title)}</title>
<link rel="stylesheet" href="{FONT_CSS}">
<style>
  body {{ font-family: "Source Sans 3", "Segoe UI", Arial, sans-serif; margin: 0; color: #000; background: #fff; }}
  main {{ max-width: 900px; margin: 0 auto; padding: 24px 16px 48px; line-height: 1.5; }}
  h1 {{ font-size: 28px; line-height: 1.2; }}
  h2 {{ font-size: 20px; margin-top: 32px; }}
  a {{ color: #00719a; }}
  textarea {{ width: 100%; font: 13px Consolas, monospace; padding: 8px; box-sizing: border-box; }}
  .phone {{ width: 375px; max-width: 100%; border: 1px solid #a6a6a6; }}
  .muted {{ color: #2d2d2d; font-size: 14px; }}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def index_page(charts, base):
    items = []
    for spec, sub, url in charts:
        items.append(
            f'<h2><a href="{esc(sub)}/">{esc(spec["title"])}</a></h2>\n'
            f'<p class="muted">Address: {esc(url)} · <a href="{esc(sub)}/data.csv">CSV</a> · '
            f'<a href="{esc(sub)}/spec.json">spec.json</a></p>\n'
            f'<p>Embed code:</p>\n<textarea rows="4" readonly>{esc(embed_code(spec, url, base))}</textarea>'
        )
    listing = "\n".join(items) if items else "<p>No charts yet.</p>"
    body = (
        "<h1>RF chart test site</h1>\n"
        "<p>Charts built from the specs in the <code>charts/</code> folder of the rf-charts-test "
        "repository. This is a test of the Route 3 process, not a public RF site.</p>\n"
        '<p><a href="test-article/">Test article page</a>: every chart embedded in an iframe, '
        "at full width and at phone width.</p>\n" + listing
    )
    return simple_page("RF chart test site", body)


def test_article(charts):
    blocks = []
    for spec, sub, url in charts:
        src = f"../{sub}/"
        frame = (f'<iframe src="{esc(src)}" title="{esc(spec["title"])}" data-rf-chart="{esc(spec["id"])}" '
                 f'width="100%" height="640" loading="lazy" style="border:0; display:block;"></iframe>')
        blocks.append(
            "<p>This paragraph stands in for the article text before the chart.</p>\n"
            f"{frame}\n"
            "<p>This paragraph stands in for the text after it. Below, the same chart at phone width.</p>\n"
            f'<div class="phone">{frame}</div>'
        )
    body = (
        "<h1>Test article page</h1>\n"
        '<p class="muted">This page stands in for an RF article, to test how charts embed. '
        "Each iframe should fit its chart exactly, with no scroll bar or gap below it.</p>\n"
        + ("\n".join(blocks) if blocks else "<p>No charts yet.</p>")
        + '\n<script src="../assets/embed.js" async></script>'
    )
    return simple_page("Test article page", body)


# ---------------------------------------------------------------- main

def summary(lines):
    """Print, and add to the run's summary page on GitHub when running there."""
    text = "\n".join(lines)
    print(text)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="site", help="output folder (default: site)")
    ap.add_argument("--base-url", default="", help="the site's address, used in embed codes")
    args = ap.parse_args()
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    base = args.base_url.rstrip("/")

    charts_dir = ROOT / "charts"
    paths = sorted(charts_dir.glob("**/spec.json")) if charts_dir.is_dir() else []
    errors, good, ids = [], [], {}
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as ex:
            errors.append(f"{rel}: not valid JSON ({ex})")
            continue
        problems = check(spec, rel)
        if problems:
            errors += problems
            continue
        if spec["id"] in ids:
            errors.append(f'{rel}: id "{spec["id"]}" is already used by {ids[spec["id"]]}')
            continue
        ids[spec["id"]] = rel
        good.append((path, spec))

    if errors:
        summary(["## Chart build: FAILED", "", "Nothing was built. Fix these and push again:", ""]
                + [f"- {e}" for e in errors])
        sys.exit(1)

    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    for files in TEMPLATE_FILES.values():
        for name in files:
            shutil.copy2(ROOT / "template" / name, out / "assets" / name)
    for name in SHARED_FILES:
        shutil.copy2(ROOT / "template" / name, out / "assets" / name)

    built = []
    for path, spec in good:
        sub = path.parent.relative_to(charts_dir)
        folder = out / sub
        folder.mkdir(parents=True, exist_ok=True)
        up = "../" * len(sub.parts)
        (folder / "index.html").write_text(chart_page(spec, up), encoding="utf-8")
        shutil.copy2(path, folder / "spec.json")
        write_csv(spec, folder / "data.csv")
        built.append((spec, sub.as_posix(), f"{base}/{sub.as_posix()}/"))

    (out / "index.html").write_text(index_page(built, base), encoding="utf-8")
    (out / "test-article").mkdir()
    (out / "test-article" / "index.html").write_text(test_article(built), encoding="utf-8")

    lines = ["## Chart build: passed", ""]
    lines += [f"- {sub}: {spec['title']}" for spec, sub, _ in built] or ["- No charts yet; template only."]
    summary(lines)


if __name__ == "__main__":
    main()
