import { createJourney } from "/assets/journey.js";
import { demoJourney } from "/assets/journey-model.js";
import "./validation.js";
import { evidenceChart } from "/assets/charts.js";
const values = [7, 7.5, 7.3, 7.8, 7.1, 7.6, 7.4],
  days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const svgNS = "http://www.w3.org/2000/svg";
function render(mode) {
  const current = [...values];
  if (mode === "missing") current[3] = null;
  if (mode === "corrected") current[3] = 6.2;
  const valid = current.filter((v) => v !== null).sort((a, b) => a - b);
  const median =
    valid.length % 2
      ? valid[(valid.length - 1) / 2]
      : (valid[valid.length / 2 - 1] + valid[valid.length / 2]) / 2;
  evidenceChart(
    document.getElementById("example-chart"),
    current.map((value, i) => ({ label: days[i], value })),
    {
      unit: "hours",
      baseline: 7.1,
      label: "Synthetic weekly sleep observations",
      corrected: mode === "corrected" ? 3 : null,
    },
  );
  document.getElementById("example-summary").textContent =
    `A median of ${median.toFixed(2)} hours across ${valid.length} recorded nights. ${(median - 7.1).toFixed(2)} hours above the illustrative baseline.`;
  document.getElementById("example-days").textContent = `${valid.length} of 7`;
  document.getElementById("example-trace").textContent =
    mode === "corrected" ? "Original + your correction" : "Source observations";
  document.getElementById("example-status").textContent = {
    complete:
      "Every displayed value can be traced to a source record and a calculation window.",
    missing:
      "One night is missing. It is excluded, not replaced with a guess or a zero.",
    corrected:
      "Thursday was corrected to 6.2 hours. The comparison is recalculated and the original is preserved.",
  }[mode];
  document
    .querySelectorAll("[data-mode]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.mode === mode)),
    );
}
document
  .querySelectorAll("[data-mode]")
  .forEach((b) => b.addEventListener("click", () => render(b.dataset.mode)));
if (document.getElementById("example-chart")) render("complete");
fetch("/site-assets/config.json")
  .then((r) => r.json())
  .then((config) => {
    if (
      config.repository_url &&
      /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/.test(config.repository_url)
    ) {
      const link = document.getElementById("repository-link");
      if (!link) return;
      link.href = config.repository_url;
      link.textContent = "View on GitHub ↗";
    }
  })
  .catch(() => {});

window.addEventListener("resize", () => {
  const selected = document.querySelector("[data-mode][aria-pressed=true]");
  if (selected) render(selected.dataset.mode);
});

// A conceptual source-alignment diagram, never a simulated health measurement.
const strandGroup = document.getElementById("source-strands");
let alignment = 1,
  alignmentFrame;
function drawAlignment(progress) {
  strandGroup.replaceChildren();
  const add = (tag, attrs, text) => {
    const node = document.createElementNS(svgNS, tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    if (text) node.textContent = text;
    strandGroup.append(node);
    return node;
  };
  for (const [x, title] of [
    [24, "SOURCE RECORDS"],
    [270, "SHARED FORMAT"],
    [490, "TRACEABLE EVIDENCE"],
  ])
    add(
      "text",
      { x, y: 24, fill: "#616b73", "font-size": 9, "letter-spacing": ".7" },
      title,
    );
  for (const x of [230, 390])
    add("line", {
      x1: x,
      x2: x,
      y1: 42,
      y2: 330,
      stroke: "#d8dde0",
      "stroke-dasharray": "2 7",
    });
  for (let i = 0; i < 18; i++) {
    const group = Math.floor(i / 6),
      local = i % 6,
      y = 64 + group * 107 + local * 10,
      end = 62 + i * 15,
      center = y + (108 + i * 8 - y) * progress;
    const color = group === 2 ? "#a3483d" : group === 1 ? "#8194a2" : "#43596b";
    const path = add("path", {
      d: `M24 ${y} H74 C165 ${y} 198 ${center} 270 ${center} H350 C428 ${center} 447 ${end} 542 ${end} H592`,
      fill: "none",
      stroke: color,
      "stroke-width": local === 2 ? 1.8 : 1,
      opacity: local === 2 ? 1 : 0.54,
    });
    add("circle", { cx: 24, cy: y, r: 2, fill: color });
    add("circle", { cx: 592, cy: end, r: 2, fill: color });
    if (local === 2) {
      add("rect", {
        x: 293,
        y: center - 4,
        width: 24,
        height: 8,
        rx: 2,
        fill: "#f8f8f5",
        stroke: color,
        "stroke-width": 1,
      });
      add("path", { d: `M300 ${center}h10`, stroke: color, "stroke-width": 1 });
    }
  }
}
if (strandGroup) {
  drawAlignment(1);
  document.querySelectorAll("[data-alignment]").forEach((button) =>
    button.addEventListener("click", () => {
      cancelAnimationFrame(alignmentFrame);
      const target = button.dataset.alignment === "aligned" ? 1 : 0,
        from = alignment,
        start = performance.now();
      document
        .querySelectorAll("[data-alignment]")
        .forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
      document.getElementById("alignment-caption").textContent = target
        ? "A shared format. Each source stays traceable."
        : "Separate records. Different formats and origins.";
      const tick = (now) => {
        const t = matchMedia("(prefers-reduced-motion: reduce)").matches
          ? 1
          : Math.min(1, (now - start) / 850);
        alignment = from + (target - from) * (1 - Math.pow(1 - t, 4));
        drawAlignment(alignment);
        if (t < 1) alignmentFrame = requestAnimationFrame(tick);
      };
      alignmentFrame = requestAnimationFrame(tick);
    }),
  );
}

// Preserve links shared before detailed sections became pages.
if (document.querySelector(".proof-overview")) {
  const oldRoutes = {
    "#compatibility": "/compatibility",
    "#evidence": "/validation#evidence",
  };
  const destination = oldRoutes[location.hash];
  if (destination) location.replace(destination);
}

const preview = document.getElementById("home-journey");
if (preview)
  createJourney(preview, { compact: true, synthetic: true }).update(
    demoJourney(),
  );
