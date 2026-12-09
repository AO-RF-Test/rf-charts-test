/* RF charts: resize script for pages that embed a chart in an iframe.
   Load it once per page; loading it again does no harm.
   It accepts height messages only from the site this script was loaded from (the chart host). */
(function () {
  if (window.__rfChartsEmbed) return;
  window.__rfChartsEmbed = true;

  var script = document.currentScript;
  var chartHost = script ? new URL(script.src, location.href).origin : null;

  window.addEventListener("message", function (e) {
    if (!chartHost || e.origin !== chartHost) return;
    var d = e.data;
    if (!d || d.type !== "rf-chart-height" || typeof d.id !== "string") return;
    var h = Math.ceil(Number(d.height));
    if (!(h > 0 && h < 5000)) return;
    var frames = document.querySelectorAll("iframe[data-rf-chart]");
    for (var i = 0; i < frames.length; i++) {
      if (frames[i].getAttribute("data-rf-chart") === d.id) frames[i].style.height = h + "px";
    }
  });
})();
