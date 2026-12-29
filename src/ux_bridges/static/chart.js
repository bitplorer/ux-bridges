/* ux-bridges: Chart.js. Load it after common.js. */
(function () {
  "use strict";
  // An exact version and its hash: the browser refuses a file that is not this one.
  var SRC = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.js";
  var HASH = "sha256-dEAdc43T4D7l37O2hBIQ/ixOrYqWDEARykugt4qf2PM=";

  function mount(el, props, emit) {
    var canvas = document.createElement("canvas");
    var hint = uxBridges.hidden(), status = uxBridges.hidden();
    var Chart = null, chart = null, ended = false;
    var at = null; // chosen with the keys: the place among the shown datasets, and the index of the point
    hint.id = el.getAttribute("data-channel-bridge-id") + "--hint";
    status.setAttribute("role", "status");

    function open(point) {
      if (point && props.clicks) emit("click", { dataset: point.datasetIndex, index: point.index });
    }

    function draw() {
      // Chart.js writes into what it gets, and `props` must stay the server's.
      var own = structuredClone({ data: props.data, options: props.options || {} });
      own.options.onClick = function (ev, points) {
        at = null;
        open(points[0]);
      };
      own.options.onHover = function (ev, points) { canvas.style.cursor = props.clicks && points.length ? "pointer" : ""; };
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) own.options.animation = false;

      canvas.setAttribute("aria-label", props.label);
      canvas.setAttribute("role", props.clicks ? "application" : "img");
      hint.textContent = props.hint || "";
      if (props.clicks) {
        canvas.tabIndex = 0;
        canvas.setAttribute("aria-describedby", hint.id);
      } else {
        canvas.removeAttribute("tabindex");
        canvas.removeAttribute("aria-describedby");
      }

      if (chart && chart.config.type === props.type) {
        // Chart.js knows a dataset by its object. A new one would start its animation again, and
        // come back if the visitor has hidden it. So the one with the same label is filled anew.
        var free = chart.data.datasets.slice();
        own.data.datasets = (own.data.datasets || []).map(function (next) {
          var place = free.findIndex(function (old) { return old.label === next.label; });
          if (place < 0) return next;
          var old = free.splice(place, 1)[0];
          Object.keys(old).forEach(function (key) { delete old[key]; });
          return Object.assign(old, next);
        });
        chart.data = own.data;
        chart.options = own.options;
        chart.update();
      } else {
        if (chart) chart.destroy();
        chart = new Chart(canvas, { type: props.type, data: own.data, options: own.options });
      }
      if (at && document.activeElement === canvas) choose(0, 0);
    }

    // The points of a dataset that are on the chart: no gaps, no slice that the visitor has hidden.
    function points(meta) {
      var values = Object.values(chart.data.datasets[meta.index].data);
      return Array.from(meta.data.keys()).filter(function (i) {
        var parsed = meta.controller.getParsed(i);
        var value = parsed && typeof parsed === "object" ? parsed[meta.vScale.axis] : parsed;
        return values[i] !== null && Number.isFinite(value) && chart.getDataVisibility(i);
      });
    }

    // Goes a step from `at`, or to the nearest point that there is, shows it and returns it.
    function choose(rows, step) {
      var shown = chart.getSortedVisibleDatasetMetas().map(function (meta) {
        return { dataset: meta.index, points: points(meta) };
      }).filter(function (set) { return set.points.length; });
      if (!shown.length) return null;
      at = at || { row: 0, index: -1 };
      at.row = Math.min(Math.max(at.row + rows, 0), shown.length - 1);
      var there = shown[at.row].points;
      var ahead = there.filter(function (i) { return step > 0 ? i > at.index : i < at.index; });
      if (step && ahead.length) at.index = step > 0 ? ahead[0] : ahead[ahead.length - 1];
      else at.index = there.reduce(function (best, i) { return Math.abs(i - at.index) < Math.abs(best - at.index) ? i : best; });
      var point = { datasetIndex: shown[at.row].dataset, index: at.index };
      chart.setActiveElements([point]);
      chart.tooltip.setActiveElements([point], { x: 0, y: 0 });
      chart.update();
      // What the tooltip shows, in its number format.
      status.textContent = chart.tooltip.title.concat(chart.tooltip.body.flatMap(function (part) { return part.lines; })).join(", ");
      return point;
    }

    canvas.addEventListener("keydown", function (ev) {
      var step = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0], Enter: [0, 0], " ": [0, 0] }[ev.key];
      if (!step || !chart || !props.clicks || ev.ctrlKey || ev.altKey || ev.metaKey) return;
      ev.preventDefault();
      var opens = ev.key === "Enter" || ev.key === " ";
      if (opens && !at) return;
      var point = at ? choose(step[0], step[1]) : choose(0, 0);
      if (opens) open(point);
    });

    canvas.addEventListener("blur", function () {
      if (!chart || !at) return;
      chart.setActiveElements([]);
      chart.tooltip.setActiveElements([], { x: 0, y: 0 });
      chart.update();
    });

    // Not `ready`: a paint does not wait for the library.
    uxBridges.library("Chart", SRC, HASH).then(function (loaded) {
      if (ended) return;
      Chart = loaded;
      el.replaceChildren(canvas, hint, status);
      draw();
    }).catch(function (error) { console.error("[ux-bridges] chart:", error); });

    return {
      update: function (next, replace) {
        props = replace ? next : Object.assign({}, props, next);
        if (chart) draw();
      },
      destroy: function () {
        ended = true;
        if (chart) chart.destroy();
        chart = null;
        el.replaceChildren();
      },
    };
  }

  uxBridges.add("chart", mount);
})();
