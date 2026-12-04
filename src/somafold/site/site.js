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
  const chart = document.getElementById("example-chart"),
    width = Math.max(260, chart.clientWidth || 700);
  chart.setAttribute("viewBox", `0 0 ${width} 260`);
  chart.replaceChildren();
  const node = (tag, attrs, text) => {
    const n = document.createElementNS(svgNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    chart.append(n);
    return n;
  };
  for (let i = 0; i < 4; i++) {
    const y = 40 + i * 60;
    node("line", { x1: 32, x2: width - 6, y1: y, y2: y, stroke: "#cbd4e7" });
    node(
      "text",
      { x: 0, y: y + 4, fill: "#4f617e", "font-size": 12 },
      `${9 - i * 3}h`,
    );
  }
  current.forEach((value, i) => {
    const step = (width - 40) / 7,
      x = 36 + i * step;
    const rect = node("rect", {
      x: x + step * 0.18,
      y: 220 - (value || 0) * 20,
      width: step * 0.64,
      height: value === null ? 2 : value * 20,
      rx: 3,
      fill:
        i === 3 && mode === "corrected"
          ? "#a75b42"
          : value === null
            ? "#8191b0"
            : "#526ac5",
    });
    const title = document.createElementNS(svgNS, "title");
    title.textContent = `${days[i]}: ${value === null ? "missing" : value + " hours"}`;
    rect.append(title);
    node(
      "text",
      {
        x: x + step / 2,
        y: 245,
        "text-anchor": "middle",
        "font-size": 12,
        fill: "#4f617e",
      },
      days[i],
    );
  });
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
render("complete");
fetch("/site-assets/config.json")
  .then((r) => r.json())
  .then((config) => {
    if (
      config.repository_url &&
      /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/.test(config.repository_url)
    ) {
      const link = document.getElementById("repository-link");
      link.href = config.repository_url;
      link.textContent = "View on GitHub ↗";
    }
  })
  .catch(() => {});

window.addEventListener("resize", () =>
  render(document.querySelector("[data-mode][aria-pressed=true]").dataset.mode),
);
