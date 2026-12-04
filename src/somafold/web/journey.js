import {
  metricInfo,
  shiftDate,
  calendar,
  valueOn,
  compareWeeks,
} from "./journey-model.js";
const format = (value) =>
  value === null
    ? "No record"
    : new Intl.NumberFormat("en", { maximumFractionDigits: 2 }).format(value);
const dateLabel = (date) =>
  new Date(date + "T12:00:00Z").toLocaleDateString("en", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
const element = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
export function createJourney(
  root,
  { compact = false, synthetic = false } = {},
) {
  let state,
    metrics = [],
    end,
    selected,
    focused = "sleep.interval",
    overlay = false,
    holding = false,
    dates = [];
  root.classList.add("health-journey");
  if (compact) root.classList.add("journey-compact");
  const header = element("div", undefined, "journey-heading"),
    title = element(
      "h2",
      compact ? "See your days connect." : "Your health, day by day.",
    ),
    caption = element("p");
  header.append(title, caption);
  const controls = element("div", undefined, "journey-controls");
  const dateField = element("label", "Window ends "),
    dateInput = element("input");
  dateInput.type = "date";
  dateField.append(dateInput);
  const previous = element("button", "Earlier week"),
    next = element("button", "Later week"),
    overlayButton = element("button", "Compare weeks"),
    hold = element("button", "Hold for previous week");
  for (const button of [previous, next, overlayButton, hold])
    button.type = "button";
  overlayButton.setAttribute("aria-pressed", "false");
  controls.append(previous, dateField, next, overlayButton);
  if (!compact) controls.append(hold);
  const empty = element(
    "p",
    "Add dated health records to explore your timeline. No example data is mixed into your account.",
    "journey-empty",
  );
  const plot = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  plot.setAttribute("viewBox", "0 0 840 300");
  plot.setAttribute("role", "img");
  plot.setAttribute(
    "aria-label",
    "Linked daily health records. Use the day slider to inspect values.",
  );
  plot.classList.add("journey-plot");
  const frame = element("div", undefined, "journey-frame");

  frame.setAttribute("role", "region");
  frame.setAttribute("aria-label", "Linked daily health timeline");
  frame.append(plot);
  const legend = element(
    "p",
    "Solid: selected week · Dashed: previous week · Gaps: no record",
    "journey-legend",
  );
  const scrubber = element("div", undefined, "journey-scrubber"),
    scrubLabel = element("label", "Explore a day "),
    range = element("input");
  range.type = "range";
  range.min = "0";
  range.max = "13";
  range.step = "1";
  scrubLabel.append(range);
  const readout = element("output");
  scrubber.append(scrubLabel, readout);
  const selector = element("div", undefined, "journey-metrics");
  selector.setAttribute("role", "group");
  selector.setAttribute("aria-label", "Focus a health metric");
  const inspector = element("div", undefined, "journey-inspector");
  inspector.setAttribute("aria-live", "polite");
  const summary = element("div", undefined, "journey-comparison");
  const note = element(
    "p",
    "Select a day to link its records. Daily aggregates follow the workspace calendar; this view does not infer within-day timing or causation.",
    "journey-note",
  );
  const status = element("p", undefined, "journey-status");
  status.setAttribute("role", "status");
  root.replaceChildren(
    header,
    controls,
    empty,
    selector,
    frame,
    legend,
    scrubber,
    inspector,
    summary,
    note,
    status,
  );
  function chooseDate(date) {
    selected = date;
    range.value = dates.indexOf(date);
    range.setAttribute("aria-valuetext", date);
    draw();
    inspect();
  }
  function svgNode(tag, attrs, text) {
    const n = document.createElementNS(plot.namespaceURI, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (text !== undefined) n.textContent = text;
    plot.append(n);
    return n;
  }
  function draw() {
    plot.replaceChildren();
    const rows = metrics.length,
      height = rows * 78 + 38;
    const width = Math.max(280, frame.clientWidth || 840),
      left = width < 500 ? 100 : 150;
    plot.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const shown = overlay ? dates.slice(7) : dates,
      x = (i) => left + (i * (width - left - 20)) / (shown.length - 1),
      selectedIndex = shown.indexOf(selected);
    for (let i = 0; i < shown.length; i++) {
      svgNode("line", {
        x1: x(i),
        x2: x(i),
        y1: 12,
        y2: height - 25,
        stroke: i === selectedIndex ? "#43596b" : "#d8dde0",
        "stroke-width": i === selectedIndex ? 1.5 : 0.6,
      });
      const stride = width < 500 ? (overlay ? 2 : 4) : overlay ? 1 : 2;
      if (
        i === shown.length - 1 ||
        (i % stride === 0 && shown.length - 1 - i >= stride)
      )
        svgNode(
          "text",
          {
            x: x(i),
            y: height - 5,
            "text-anchor": "middle",
            fill: "#616b73",
            "font-size": 11,
          },
          dateLabel(shown[i]),
        );
    }
    metrics.forEach((metric, r) => {
      const key = metric.metric_key,
        name =
          width < 500 && key === "heart.resting_rate"
            ? "Resting HR"
            : metricInfo[key][0],
        unit = metricInfo[key][1],
        top = r * 78 + 18;
      const values = dates
          .map((d) => valueOn(metric, d))
          .filter((v) => v !== null),
        max = key === "diary.energy" ? 5 : Math.max(...values, 1) * 1.1;
      svgNode(
        "text",
        {
          x: 8,
          y: top + 18,
          fill: key === focused ? "#222a30" : "#616b73",
          "font-size": 13,
          "font-weight": key === focused ? 650 : 400,
        },
        name,
      );
      svgNode(
        "text",
        { x: 8, y: top + 36, fill: "#616b73", "font-size": 10 },
        `0–${format(max)} ${unit === "/ 5" ? "points" : unit}`,
      );
      function series(dayList, dashed) {
        let path = "",
          open = false;
        dayList.forEach((day, i) => {
          const value = valueOn(metric, day);
          if (value === null) {
            open = false;
            return;
          }
          const px = x(i),
            py = top + 50 - (value / max) * 42;
          path += `${open ? "L" : "M"}${px},${py} `;
          open = true;
        });
        svgNode("path", {
          d: path,
          fill: "none",
          stroke: dashed ? "#6e8190" : "#43596b",
          "stroke-width": key === focused ? 2.5 : 1.6,
          "stroke-dasharray": dashed ? "5 5" : "none",
        });
        dayList.forEach((day, i) => {
          const value = valueOn(metric, day);
          if (value === null) return;
          svgNode("circle", {
            cx: x(i),
            cy: top + 50 - (value / max) * 42,
            r: day === (holding ? shiftDate(selected, -7) : selected) ? 5 : 2.6,
            fill: dashed ? "#f8f8f5" : "#43596b",
            stroke: "#43596b",
            "stroke-width": 1,
          });
        });
      }
      if (overlay) series(dates.slice(0, 7), true);
      if (!holding) series(shown, false);
    });
  }
  function inspect() {
    const displayDate = holding ? shiftDate(selected, -7) : selected;
    readout.textContent =
      dateLabel(displayDate) +
      " · " +
      displayDate +
      (holding ? " · Previous week" : "");
    inspector.replaceChildren();
    metrics.forEach((metric) => {
      const key = metric.metric_key,
        value = valueOn(metric, displayDate),
        unit = metricInfo[key][1];
      const card = element(
        "div",
        undefined,
        key === focused ? "is-focused" : "",
      );
      card.append(
        element("span", metricInfo[key][0]),
        element("strong", format(value) + (value === null ? "" : ` ${unit}`)),
      );
      const prior = valueOn(metric, shiftDate(displayDate, -7));
      card.append(
        element(
          "small",
          `7 days earlier: ${format(prior)}${prior === null ? "" : ` ${unit}`}`,
        ),
      );
      inspector.append(card);
    });
    const metric = metrics.find((m) => m.metric_key === focused) || metrics[0],
      result = compareWeeks(metric, end),
      unit = metricInfo[metric.metric_key][1];
    summary.replaceChildren(
      element(
        "h3",
        `${metricInfo[metric.metric_key][0]} · Two-week comparison`,
      ),
    );
    const grid = element("div", undefined, "journey-week-values");
    for (const [label, value, count, start, finish] of [
      ["Previous 7 days", result.prior, result.priorCount, dates[0], dates[6]],
      ["Latest 7 days", result.recent, result.recentCount, dates[7], dates[13]],
    ]) {
      const cell = element("div");
      cell.append(
        element("span", label),
        element("strong", format(value) + (value === null ? "" : ` ${unit}`)),
        element(
          "small",
          `${dateLabel(start)}–${dateLabel(finish)} · ${count}/7 recorded days`,
        ),
      );
      grid.append(cell);
    }
    summary.append(
      grid,
      element(
        "p",
        result.delta === null
          ? "Incomplete coverage. A change estimate needs seven recorded days in each week."
          : `${result.delta >= 0 ? "+" : ""}${format(result.delta)} ${unit} change in daily median. Descriptive comparison, not a health score.`,
      ),
    );
  }
  function render() {
    metrics = (state.metrics || []).filter((m) => metricInfo[m.metric_key]);
    if (compact) metrics = metrics.slice(0, 3);
    const available = metrics
      .flatMap((m) =>
        (m.daily || [])
          .filter(
            (d) => typeof d.value === "number" && Number.isFinite(d.value),
          )
          .map((d) => d.date),
      )
      .sort();
    const has = available.length > 0;
    empty.hidden = has;
    [
      controls,
      selector,
      frame,
      legend,
      scrubber,
      inspector,
      summary,
      note,
    ].forEach((n) => (n.hidden = !has));
    if (!has) {
      for (const node of [plot, inspector, summary, selector])
        node.replaceChildren();
      readout.textContent = "";
      dateInput.value = "";
      end = undefined;
      selected = undefined;
      dates = [];
      caption.textContent = synthetic
        ? "Synthetic interactive example"
        : "Your recorded daily aggregates";
      status.textContent = "";
      return;
    }
    if (!end || end > available.at(-1) || end < available[0])
      end = available.at(-1);
    dates = calendar(end);
    if (!dates.includes(selected)) selected = end;
    if (!metrics.some((m) => m.metric_key === focused))
      focused = metrics[0].metric_key;
    dateInput.min = available[0];
    dateInput.max = available.at(-1);
    dateInput.value = end;
    previous.disabled = shiftDate(end, -7) < available[0];
    next.disabled = end >= available.at(-1);
    selector.replaceChildren();
    metrics.forEach((m) => {
      const btn = element("button", metricInfo[m.metric_key][0]);
      btn.type = "button";
      btn.setAttribute("aria-pressed", String(m.metric_key === focused));
      btn.onclick = () => {
        focused = m.metric_key;
        render();
      };
      selector.append(btn);
    });
    range.min = overlay ? "7" : "0";
    if (overlay && dates.indexOf(selected) < 7) selected = dates[7];
    legend.textContent = overlay
      ? "Solid: latest 7 days · Dashed: previous 7 days, aligned by weekday · Gaps: no record"
      : "14 calendar days · Each lane has its own zero-based scale · Gaps: no record";
    hold.disabled = !overlay;
    hold.title = overlay
      ? "Press and hold, or hold Space, to inspect the previous week"
      : "Enable Compare weeks first";
    hold.textContent = holding ? "Previous week" : "Hold for previous week";
    status.textContent = ["stale", "recomputing", "queued"].includes(
      state.status,
    )
      ? "Records changed. These aggregates are awaiting recalculation."
      : "";
    caption.textContent = synthetic
      ? "Synthetic interactive example · Illustrative patterns, not research results or your data."
      : (state.warnings || []).includes("synthetic_data_present")
        ? "Your imported records include synthetic examples."
        : "Your recorded daily aggregates · No invented values.";
    chooseDate(selected);
  }
  function release() {
    if (holding) {
      holding = false;
      render();
    }
  }
  previous.onclick = () => {
    end = shiftDate(end, -7);
    render();
  };
  next.onclick = () => {
    end = shiftDate(end, 7);
    render();
  };
  dateInput.onchange = () => {
    if (dateInput.value && dateInput.checkValidity()) {
      end = dateInput.value;
      render();
    } else dateInput.value = end;
  };
  range.oninput = () => chooseDate(dates[Number(range.value)]);
  overlayButton.onclick = () => {
    overlay = !overlay;
    holding = false;
    overlayButton.setAttribute("aria-pressed", String(overlay));
    render();
  };
  hold.onpointerdown = (e) => {
    if (!overlay) return;
    e.preventDefault();
    hold.setPointerCapture(e.pointerId);
    holding = true;
    render();
  };
  hold.onpointerup = release;
  hold.onpointercancel = release;
  hold.onlostpointercapture = release;
  hold.onblur = release;
  hold.onkeydown = (e) => {
    if (overlay && [" ", "Enter"].includes(e.key)) {
      e.preventDefault();
      holding = true;
      render();
    }
  };
  hold.onkeyup = release;
  const hide = () => {
    if (document.hidden) release();
  };
  document.addEventListener("visibilitychange", hide);
  plot.onclick = (e) => {
    const rect = plot.getBoundingClientRect(),
      px = e.clientX - rect.left,
      left = rect.width < 500 ? 100 : 150,
      count = overlay ? 7 : 14;
    const i = Math.max(
      0,
      Math.min(
        count - 1,
        Math.round(((px - left) / (rect.width - left - 20)) * (count - 1)),
      ),
    );
    chooseDate(dates[i + (overlay ? 7 : 0)]);
  };
  const resize = new ResizeObserver(() => {
    if (metrics.length && dates.length) draw();
  });
  resize.observe(frame);
  return {
    update(nextState) {
      state = nextState;
      render();
    },
    destroy() {
      resize.disconnect();
      document.removeEventListener("visibilitychange", hide);
      root.replaceChildren();
    },
  };
}
