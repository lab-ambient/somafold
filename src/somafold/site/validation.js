const $ = (id) => document.getElementById(id);
let report,
  metric,
  selected = 0,
  timer = null;
const format = (value) =>
  new Intl.NumberFormat("en", { maximumFractionDigits: 3 }).format(value);
function stop() {
  clearInterval(timer);
  timer = null;
  $("validation-play").textContent = "Replay cases";
  $("validation-play").setAttribute("aria-pressed", "false");
}
function select(index) {
  selected = index;
  const point = metric.points[index];
  $("validation-case").value = index;
  $("validation-position").textContent = point
    ? `${index + 1} / ${metric.points.length}`
    : "Text checks";
  $("validation-record").textContent = point
    ? `${point.dataset} · ${point.label}`
    : "7 exact text round-trips";
  $("validation-values").textContent = point
    ? `Reference ${format(point.reference)} · Service ${format(point.actual)} ${metric.unit}`
    : "Unicode and markup-like characters retained; no interpretation inferred.";
  document.querySelectorAll("[data-evaluation-point]").forEach((p, i) => {
    p.setAttribute("r", i === index ? "6" : "3");
    p.setAttribute("fill", i === index ? "#43596b" : "#6e8190");
    p.setAttribute("aria-pressed", String(i === index));
  });
}
function draw() {
  const svg = $("validation-chart");
  svg.replaceChildren();
  const width = Math.max(260, svg.parentElement.clientWidth),
    height = 300,
    left = 48,
    right = 22,
    top = 24,
    bottom = 252;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const add = (tag, attrs, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (text !== undefined) n.textContent = text;
    svg.append(n);
    return n;
  };
  if (!metric.points.length) {
    add(
      "text",
      {
        x: width / 2,
        y: 125,
        "text-anchor": "middle",
        fill: "#43596b",
        "font-size": 24,
      },
      "Text stays text.",
    );
    add(
      "text",
      {
        x: width / 2,
        y: 154,
        "text-anchor": "middle",
        fill: "#616b73",
        "font-size": 12,
      },
      "Exact preservation, without an invented score.",
    );
    return;
  }
  const max =
      Math.max(...metric.points.flatMap((p) => [p.reference, p.actual]), 1) *
      1.06,
    x = (v) => left + (v / max) * (width - left - right),
    y = (v) => bottom - (v / max) * (bottom - top);
  for (let i = 0; i <= 3; i++) {
    const value = (max * i) / 3;
    add("line", {
      x1: left,
      x2: width - right,
      y1: y(value),
      y2: y(value),
      stroke: "#d8dde0",
    });
    add(
      "text",
      {
        x: left - 9,
        y: y(value) + 4,
        "text-anchor": "end",
        fill: "#616b73",
        "font-size": 10,
      },
      new Intl.NumberFormat("en", { maximumFractionDigits: 0 }).format(value),
    );
    add(
      "text",
      {
        x: x(value),
        y: bottom + 20,
        "text-anchor": "middle",
        fill: "#616b73",
        "font-size": 10,
      },
      new Intl.NumberFormat("en", { maximumFractionDigits: 0 }).format(value),
    );
  }
  add("line", {
    x1: left,
    x2: width - right,
    y1: bottom,
    y2: top,
    stroke: "#8194a2",
    "stroke-dasharray": "4 5",
  });
  add(
    "text",
    { x: left, y: 13, fill: "#616b73", "font-size": 11 },
    `Service · ${metric.unit}`,
  );
  add(
    "text",
    {
      x: width - right,
      y: height - 4,
      "text-anchor": "end",
      fill: "#616b73",
      "font-size": 11,
    },
    `Reference · ${metric.unit}`,
  );
  metric.points.forEach((p, i) => {
    const n = add("circle", {
      cx: x(p.reference),
      cy: y(p.actual),
      r: 3,
      fill: "#6e8190",
      tabindex: 0,
      role: "button",
      "data-evaluation-point": i,
      "aria-label": `${p.dataset} ${p.label}: reference ${format(p.reference)}, service ${format(p.actual)} ${metric.unit}`,
    });
    n.addEventListener("pointerenter", () => select(i));
    n.addEventListener("focus", () => {
      stop();
      select(i);
    });
    n.addEventListener("click", () => {
      stop();
      select(i);
    });
    n.addEventListener("keydown", (e) => {
      if (["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) {
        e.preventDefault();
        const next =
          e.key === "Home"
            ? 0
            : e.key === "End"
              ? metric.points.length - 1
              : (i + (e.key === "ArrowRight" ? 1 : -1) + metric.points.length) %
                metric.points.length;
        svg.querySelectorAll("circle")[next].focus();
      }
    });
  });
  select(selected);
}
function show(key) {
  stop();
  metric = report.metrics.find((m) => m.key === key);
  selected = 0;
  $("validation-name").textContent = metric.name;
  $("validation-kind").textContent = metric.kind + " · " + report.scope;
  $("validation-count").textContent = format(metric.cases);
  $("validation-error").textContent =
    metric.max_error === null
      ? "Not a numeric metric"
      : metric.max_error === 0
        ? `0 ${metric.unit}`
        : metric.max_error < 1e-8
          ? `< 0.00000001 ${metric.unit}`
          : `${format(metric.max_error)} ${metric.unit}`;
  $("validation-population").textContent = metric.participants;
  $("validation-method").textContent = metric.method;
  $("validation-limit").textContent = metric.limit;
  $("validation-plot-label").textContent = metric.points.length
    ? "Calculation agreement"
    : "Storage contract";
  $("validation-case").max = Math.max(0, metric.points.length - 1);
  $("validation-case").disabled = !metric.points.length;
  $("validation-play").disabled = !metric.points.length;
  $("validation-sample").textContent = metric.points.length
    ? `Showing ${metric.points.length} of ${format(metric.cases)} evaluated comparisons. Points are independent cases, not a single person's time series. The dashed line means exact agreement.`
    : "Synthetic fixtures test text preservation only.";
  document
    .querySelectorAll("[data-evaluation-metric]")
    .forEach((b) =>
      b.setAttribute(
        "aria-pressed",
        String(b.dataset.evaluationMetric === key),
      ),
    );
  draw();
  select(0);
}
async function load() {
  try {
    const response = await fetch("/site-assets/validation-data.json");
    if (!response.ok) throw new Error();
    report = await response.json();
    for (const m of report.metrics) {
      const b = document.createElement("button");
      b.textContent = m.name;
      b.dataset.evaluationMetric = m.key;
      b.addEventListener("click", () => show(m.key));
      $("validation-tabs").append(b);
    }
    for (const source of report.sources) {
      const li = document.createElement("li"),
        a = document.createElement("a");
      a.href = source.url;
      a.textContent = source.name;
      li.append(a, document.createTextNode(` · ${source.license}`));
      $("validation-sources").append(li);
    }
    $("validation-content").hidden = false;
    $("validation-loading").hidden = true;
    show(report.metrics[0].key);
  } catch {
    $("validation-loading").textContent =
      "The evaluation could not load. Refresh to retry, or read the research reports on GitHub.";
  }
}
if ($("validation-content")) {
  load();
  $("validation-case").addEventListener("input", (e) => {
    stop();
    select(Number(e.target.value));
  });
  $("validation-play").addEventListener("click", () => {
    if (timer) {
      stop();
      return;
    }
    $("validation-play").textContent = "Pause replay";
    $("validation-play").setAttribute("aria-pressed", "true");
    timer = setInterval(
      () => {
        select((selected + 1) % metric.points.length);
        if (selected === metric.points.length - 1) stop();
      },
      matchMedia("(prefers-reduced-motion: reduce)").matches ? 1600 : 900,
    );
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  window.addEventListener("resize", () => {
    if (metric) draw();
  });
}
const providerCopy = {
  apple:
    "Steps, resting heart rate, SDNN and sleep records. Native HealthKit sync requires a signed host app and consent; Apple Health XML supports file import.",
  android:
    "Steps, resting heart rate, RMSSD and sleep stages. The Android library supports paginated reads and durable incremental sync. A host app, consent and device validation are required.",
  files:
    "Canonical JSON and CSV carry every supported metric, including self-reported energy and journal records. Preview imports before committing; your own device can use the versioned HTTP sync contract.",
};
document.querySelectorAll("[data-provider]").forEach((b) =>
  b.addEventListener("click", () => {
    document
      .querySelectorAll("[data-provider]")
      .forEach((n) => n.setAttribute("aria-pressed", String(n === b)));
    $("compatibility-detail").textContent = providerCopy[b.dataset.provider];
  }),
);
