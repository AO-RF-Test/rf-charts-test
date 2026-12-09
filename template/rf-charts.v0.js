/* RF charts template, version 0 (test).
   Draws the panels of a chart spec as SVG line charts, in RF house style.
   Usage on a chart page:  RFCharts.render(document.getElementById("chart"), "spec.json");
   The spec format is described in template/README.md.
   v0 supports line charts (with markers, solid or dashed), one or more panels,
   and positioned labels. Anything else is out of scope for the test. */
(function () {
  "use strict";

  // House palette (rf-charts/style-conventions.md). Specs use the names, never hex codes.
  var COLOURS = {
    "rf-blue": "#00719a",
    "rf-red": "#f04b4c",
    "rf-green": "#33bf94",
    "rf-paleblue": "#9cd0e7",
    "rf-orange": "#db9a2a",
    "rf-purple": "#9c85d7",
    "rf-grey": "#2d2d2d"
  };
  var GRID = "#a6a6a6";
  var MUTED = "#2d2d2d";
  var NS = "http://www.w3.org/2000/svg";

  function colour(name) {
    if (!COLOURS[name]) throw new Error("Unknown colour name in spec: " + name);
    return COLOURS[name];
  }

  // Number formats. Zero prints bare ("£0", "0%"), as the Data Style Guide requires.
  function fmt(v, f, dp) {
    if (v === null || v === undefined) return "";
    var d = dp === undefined ? (f.dp || 0) : dp;
    var x = f.type === "percent" ? v * 100 : v;
    if (Math.abs(x) < Math.pow(10, -d) / 2) x = 0;
    if (x === 0) return f.type === "gbp-bn" ? "£0" : f.type === "percent" ? "0%" : "0";
    var s = Math.abs(x).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });
    var sign = x < 0 ? "-" : "";
    if (f.type === "gbp-bn") return sign + "£" + s + "bn";
    if (f.type === "percent") return sign + s + "%";
    return sign + s;
  }

  // Financial years go over two lines, hyphen on the top line: "2025-" above "26".
  function catLines(c) {
    var m = /^(\d{4})-(\d{2})$/.exec(c);
    return m ? [m[1] + "-", m[2]] : [c];
  }

  function el(tag, cls) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    return e;
  }

  function svgEl(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function multiline(parent, lines, x, y, attrs) {
    var t = svgEl("text", attrs, parent);
    t.setAttribute("x", x);
    t.setAttribute("y", y);
    lines.forEach(function (line, i) {
      var ts = svgEl("tspan", { x: x, dy: i === 0 ? 0 : "1.15em" }, t);
      ts.textContent = line;
    });
    return t;
  }

  function drawPanel(plot, spec, panel) {
    var W = plot.clientWidth;
    if (!W || W === plot._rfWidth) return;
    plot._rfWidth = W;

    var cats = spec.categories;
    var n = cats.length;
    var ax = panel.valAxis;
    var f = ax.format;
    var fs = W < 420 ? 13 : 15;
    var H = Math.round(Math.max(260, Math.min(400, W * 0.85)));

    var ticks = [];
    for (var t = ax.min; t <= ax.max + ax.step / 1e6; t += ax.step) ticks.push(+t.toFixed(10));
    var tickText = ticks.map(function (v) { return fmt(v, f, f.axisDp || 0); });
    var longest = Math.max.apply(null, tickText.map(function (s) { return s.length; }));

    var m = { l: Math.ceil(longest * fs * 0.56) + 10, r: 20, t: 10, b: Math.ceil(fs * 2.6) + 8 };
    var pw = W - m.l - m.r;
    var ph = H - m.t - m.b;
    function X(i) { return m.l + (n === 1 ? pw / 2 : (i * pw) / (n - 1)); }
    function Y(v) { return m.t + ((ax.max - v) / (ax.max - ax.min)) * ph; }

    plot.innerHTML = "";
    var svg = svgEl("svg", {
      width: W, height: H, viewBox: "0 0 " + W + " " + H,
      role: "img", "aria-label": panel.title + ". The data is in the table below the chart."
    }, plot);
    svg.style.fontSize = fs + "px";

    // Horizontal gridlines and value labels
    ticks.forEach(function (v, i) {
      var y = Math.round(Y(v)) + 0.5;
      svgEl("line", { x1: m.l, x2: W - m.r, y1: y, y2: y, stroke: GRID, "stroke-width": 1 }, svg);
      var lab = svgEl("text", { x: m.l - 8, y: y, "text-anchor": "end", dy: "0.35em", fill: "#000" }, svg);
      lab.textContent = tickText[i];
    });

    // Category labels; every other one on narrow screens
    var every = W < 340 ? 2 : 1;
    cats.forEach(function (c, i) {
      if (i % every) return;
      multiline(svg, catLines(c), X(i), H - m.b + fs + 6, { "text-anchor": "middle", fill: "#000" });
    });

    // Series: lines first, then markers on top
    panel.series.forEach(function (s) {
      var col = colour(s.colour);
      var d = "";
      var pen = false;
      s.values.forEach(function (v, i) {
        if (v === null || v === undefined) { pen = false; return; }
        d += (pen ? "L" : "M") + X(i).toFixed(1) + "," + Y(v).toFixed(1);
        pen = true;
      });
      var attrs = { d: d, fill: "none", stroke: col, "stroke-width": 2, "stroke-linejoin": "round" };
      if (s.line === "dashed") attrs["stroke-dasharray"] = "7 5";
      svgEl("path", attrs, svg);
    });
    panel.series.forEach(function (s) {
      var col = colour(s.colour);
      // Markers: circle, filled in the series colour on a solid line, white on a dashed line
      if (s.markers === false) return;
      s.values.forEach(function (v, i) {
        if (v === null || v === undefined) return;
        svgEl("circle", {
          cx: X(i).toFixed(1), cy: Y(v).toFixed(1), r: 4.5,
          fill: s.line === "dashed" ? "#fff" : col, stroke: col, "stroke-width": 2
        }, svg);
      });
    });

    // Labels on the chart, in the series colour, kept inside the drawing
    (panel.labels || []).forEach(function (lb) {
      var col = colour(panel.series[lb.series].colour);
      var anchor = lb.align === "left" ? "start" : lb.align === "right" ? "end" : "middle";
      var lines = [].concat(lb.text);
      var txt = multiline(svg, lines, X(lb.x), Y(lb.y), { "text-anchor": anchor, fill: col });
      txt.setAttribute("transform", "translate(0," + (-(lines.length - 1) * fs * 0.575 + fs * 0.35).toFixed(1) + ")");
      var bb = txt.getBBox();
      var shift = 0;
      if (bb.x + bb.width > W - 2) shift = W - 2 - (bb.x + bb.width);
      if (bb.x + shift < m.l + 2) shift = m.l + 2 - bb.x;
      if (shift) txt.setAttribute("transform", "translate(" + shift.toFixed(1) + "," + (-(lines.length - 1) * fs * 0.575 + fs * 0.35).toFixed(1) + ")");
    });

    // Hover and touch: a guide line and the values for the nearest year
    var guide = svgEl("line", { y1: m.t, y2: m.t + ph, stroke: MUTED, "stroke-width": 1, "stroke-dasharray": "2 3", visibility: "hidden" }, svg);
    var hit = svgEl("rect", { x: m.l - 10, y: m.t, width: pw + 20, height: ph, fill: "transparent" }, svg);
    var tip = el("div", "rf-tip");
    plot.appendChild(tip);
    function show(evt) {
      var r = svg.getBoundingClientRect();
      var i = Math.round(((evt.clientX - r.left - m.l) / pw) * (n - 1));
      i = Math.max(0, Math.min(n - 1, i));
      guide.setAttribute("x1", X(i));
      guide.setAttribute("x2", X(i));
      guide.setAttribute("visibility", "visible");
      tip.innerHTML = "";
      var head = el("strong");
      head.textContent = cats[i];
      tip.appendChild(head);
      panel.series.forEach(function (s) {
        var row = el("div");
        row.style.color = colour(s.colour);
        row.textContent = s.name + ": " + (s.values[i] === null || s.values[i] === undefined ? "no data" : fmt(s.values[i], f, f.dp));
        tip.appendChild(row);
      });
      tip.style.display = "block";
      var left = X(i) + 12;
      if (left + tip.offsetWidth > W) left = X(i) - 12 - tip.offsetWidth;
      tip.style.left = Math.max(0, left) + "px";
      tip.style.top = m.t + "px";
    }
    function hide() { guide.setAttribute("visibility", "hidden"); tip.style.display = "none"; }
    hit.addEventListener("pointermove", show);
    hit.addEventListener("pointerdown", show);
    hit.addEventListener("pointerleave", hide);
  }

  // Tell the page that embeds this chart how tall it is, so the iframe fits (see embed.js)
  var lastHeight = 0;
  function notifyHeight(id) {
    if (window.parent === window) return;
    var h = document.documentElement.scrollHeight;
    if (h === lastHeight) return;
    lastHeight = h;
    window.parent.postMessage({ type: "rf-chart-height", id: id, height: h }, "*");
  }

  function render(fig, spec) {
    if (typeof spec === "string") {
      return fetch(spec)
        .then(function (r) {
          if (!r.ok) throw new Error("Could not load " + spec + " (" + r.status + ")");
          return r.json();
        })
        .then(function (s) { return render(fig, s); });
    }
    var holder = fig.querySelector(".rf-panels");
    holder.innerHTML = "";
    var plots = spec.panels.map(function (panel) {
      var wrap = el("div", "rf-panel");
      var h = el("h3", "rf-panel-title");
      h.textContent = panel.title;
      wrap.appendChild(h);
      var plot = el("div", "rf-plot");
      wrap.appendChild(plot);
      holder.appendChild(wrap);
      return { plot: plot, panel: panel };
    });
    function redraw() {
      plots.forEach(function (p) { drawPanel(p.plot, spec, p.panel); });
      notifyHeight(spec.id);
    }
    var ro = new ResizeObserver(redraw);
    ro.observe(holder);
    var bodyRo = new ResizeObserver(function () { notifyHeight(spec.id); });
    bodyRo.observe(document.body);
    redraw();
  }

  window.RFCharts = { render: render, format: fmt, version: "v0" };
})();
