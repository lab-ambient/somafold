// Shared, accessible evidence chart. Missing observations are never drawn as zeros.
const NS = "http://www.w3.org/2000/svg";
export function evidenceChart(
  svg,
  data,
  {
    unit = "hours",
    baseline = null,
    label = "Recorded observations",
    corrected = null,
  } = {},
) {
  const width = Math.max(260, svg.parentElement.clientWidth),
    left = 38,
    right = 12,
    top = 34,
    bottom = 208,
    plot = width - left - right;
  svg.replaceChildren();
  svg.classList.add("evidence-plot");
  svg.setAttribute("viewBox", `0 0 ${width} 248`);
  svg.setAttribute("role", "group");
  svg.setAttribute("aria-label", label);
  const make = (tag, attrs = {}, text, parent = svg) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs))
      node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  };
  const values = data
      .filter((d) => Number.isFinite(d.value))
      .map((d) => d.value),
    rawStep = (Math.max(...values, baseline || 0, 1) * 1.12) / 3,
    magnitude = 10 ** Math.floor(Math.log10(rawStep)),
    tick =
      [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(
        (n) => n >= rawStep / magnitude,
      ) * magnitude,
    max = tick * 3;
  const y = (value) => bottom - (value / max) * (bottom - top),
    fmt = (value) => Number(value.toFixed(2)).toString();
  let inspector = svg.nextElementSibling;
  if (!inspector?.classList.contains("chart-inspector")) {
    inspector = document.createElement("div");
    inspector.className = "chart-inspector";
    inspector.setAttribute("aria-live", "polite");
    svg.after(inspector);
  }
  for (let i = 0; i <= 3; i++) {
    const value = (max * i) / 3,
      py = y(value);
    make("line", {
      x1: left,
      x2: width - right,
      y1: py,
      y2: py,
      stroke: "#d8dde0",
    });
    make(
      "text",
      {
        x: left - 9,
        y: py + 4,
        "text-anchor": "end",
        fill: "#616b73",
        "font-size": 11,
      },
      fmt(value),
    );
  }
  make("text", { x: left, y: 15, fill: "#616b73", "font-size": 11 }, unit);
  const step = plot / data.length,
    bars = [];
  const select = (index) => {
    const d = data[index];
    bars.forEach((bar, i) => {
      bar.setAttribute(
        "fill",
        data[i].value === null
          ? "none"
          : i === index
            ? "#43596b"
            : i === corrected
              ? "#a3483d"
              : "#aabac5",
      );
    });
    inspector.replaceChildren();
    const value = document.createElement("strong");
    value.textContent = `${d.label} · ${d.value === null ? "No record" : fmt(d.value) + " " + unit}`;
    const detail = document.createElement("span");
    detail.textContent =
      d.value === null
        ? "Excluded from the calculation"
        : index === corrected
          ? "Your correction · original retained"
          : baseline === null
            ? "Recorded observation · no established baseline"
            : `${d.value - baseline >= 0 ? "+" : ""}${fmt(d.value - baseline)} ${unit} from baseline`;
    inspector.append(value, detail);
  };
  data.forEach((d, i) => {
    const x = left + i * step,
      barWidth = Math.min(42, step * 0.55),
      group = make("g", {
        class: "plot-target",
        tabindex: 0,
        role: "button",
        "aria-label": `${d.label}: ${d.value === null ? "No record" : fmt(d.value) + " " + unit}`,
      });
    make(
      "rect",
      { x, y: top, width: step, height: bottom - top, fill: "transparent" },
      undefined,
      group,
    );
    const bar = make(
      "rect",
      {
        x: x + (step - barWidth) / 2,
        y: d.value === null ? bottom - 5 : y(d.value),
        width: barWidth,
        height: d.value === null ? 5 : Math.max(1, bottom - y(d.value)),
        rx: 2,
        fill: d.value === null ? "none" : "#aabac5",
        ...(d.value === null
          ? { stroke: "#616b73", "stroke-dasharray": "3 3" }
          : {}),
      },
      undefined,
      group,
    );
    bars.push(bar);
    if (data.length <= 7 && d.value !== null)
      make(
        "text",
        {
          x: x + step / 2,
          y: y(d.value) - 9,
          "text-anchor": "middle",
          fill: "#43596b",
          "font-size": 11,
        },
        fmt(d.value),
      );
    if (i % Math.max(1, Math.ceil(data.length / (width < 450 ? 4 : 7))) === 0)
      make(
        "text",
        {
          x: x + step / 2,
          y: 232,
          "text-anchor": "middle",
          fill: "#616b73",
          "font-size": 11,
        },
        d.label,
      );
    group.addEventListener("pointerenter", () => select(i));
    group.addEventListener("focus", () => select(i));
    group.addEventListener("click", () => select(i));
    group.addEventListener("keydown", (event) => {
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        const next =
          event.key === "Home"
            ? 0
            : event.key === "End"
              ? data.length - 1
              : (i + (event.key === "ArrowRight" ? 1 : -1) + data.length) %
                data.length;
        svg.querySelectorAll(".plot-target")[next].focus();
      } else if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select(i);
      }
    });
  });
  if (baseline !== null) {
    make("line", {
      x1: left,
      x2: width - right,
      y1: y(baseline),
      y2: y(baseline),
      stroke: "#43596b",
      "stroke-dasharray": "5 5",
      "pointer-events": "none",
    });
    make(
      "text",
      {
        x: width - right,
        y: 15,
        "text-anchor": "end",
        fill: "#43596b",
        "font-size": 11,
      },
      `Baseline ${fmt(baseline)} ${unit}`,
    );
  }
  select(corrected ?? Math.max(0, data.length - 1));
}
