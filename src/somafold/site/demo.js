import { createJourney } from "/assets/journey.js";
import { demoJourney } from "/assets/journey-model.js";
const $ = (id) => document.getElementById(id),
  sleepStages = new Set([
    "Sleep stage 1",
    "Sleep stage 2",
    "Sleep stage 3",
    "Sleep stage 4",
    "Sleep stage R",
  ]);
let dataset,
  recordingIndex = 0,
  offset = 0;
const corrections = new Map();
const elapsed = (seconds) =>
  `${Math.floor(seconds / 3600)}h ${String(Math.floor((seconds % 3600) / 60)).padStart(2, "0")}m`;
function annotationStage(record) {
  return corrections.has(record.id) ? "Sleep stage W" : record.stage;
}
function render() {
  const recording = dataset.recordings[recordingIndex],
    rows = recording.annotations;
  renderSleepProfile(rows);
  const original = rows
      .filter((r) => sleepStages.has(r.stage))
      .reduce((n, r) => n + r.duration_seconds, 0),
    total = rows
      .filter((r) => sleepStages.has(annotationStage(r)))
      .reduce((n, r) => n + r.duration_seconds, 0);
  $("demo-total").textContent = `${(total / 3600).toFixed(2)} hours`;
  $("demo-change").textContent =
    total === original
      ? "Original expert annotations"
      : `${((original - total) / 60).toFixed(1)} fewer minutes after your correction`;
  $("demo-count").textContent = `${rows.length} annotations`;
  $("demo-provenance").textContent = dataset.notice + " " + dataset.citation;
  $("demo-hash").textContent =
    `${recording.name} · SHA-256 ${recording.sha256}`;
  const filter = $("demo-filter").value,
    filtered = rows.filter(
      (r) =>
        filter === "all" ||
        (filter === "sleep" && sleepStages.has(annotationStage(r))) ||
        (filter === "corrected" && corrections.has(r.id)),
    );
  offset = Math.min(
    offset,
    Math.max(0, Math.floor((filtered.length - 1) / 20) * 20),
  );
  $("demo-records").replaceChildren();
  for (const row of filtered.slice(offset, offset + 20)) {
    const tr = document.createElement("tr");
    for (const value of [
      elapsed(row.start_seconds),
      `${row.duration_seconds / 60} min`,
      row.stage.replace("Sleep stage ", "Stage "),
      corrections.has(row.id)
        ? "Awake · your correction"
        : row.stage.replace("Sleep stage ", "Stage "),
    ]) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.append(td);
    }
    const td = document.createElement("td");
    if (sleepStages.has(row.stage)) {
      const button = document.createElement("button");
      button.textContent = corrections.has(row.id)
        ? "Restore original"
        : "Mark as awake";
      button.addEventListener("click", () => toggle(row));
      td.append(button);
    } else td.textContent = "Original retained";
    tr.append(td);
    $("demo-records").append(tr);
  }
  $("demo-page").textContent = filtered.length
    ? `${offset + 1}–${Math.min(offset + 20, filtered.length)} of ${filtered.length}`
    : "No matching annotations";
  $("demo-previous").disabled = offset === 0;
  $("demo-next").disabled = offset + 20 >= filtered.length;
}
function toggle(row) {
  if (corrections.has(row.id)) {
    corrections.delete(row.id);
    $("demo-explanation").textContent =
      `Restored ${row.duration_seconds / 60} minutes from the original ${row.stage.toLowerCase()} annotation.`;
  } else {
    corrections.set(row.id, true);
    $("demo-explanation").textContent =
      `${row.duration_seconds / 60} minutes at ${elapsed(row.start_seconds)} now count as awake. The original ${row.stage.toLowerCase()} is retained. The sleep total has been recalculated.`;
  }
  render();
}
try {
  const response = await fetch("/site-assets/demo-data.json");
  if (!response.ok)
    throw new Error("Could not load the public example. Refresh to retry.");
  dataset = await response.json();
  dataset.recordings.forEach((r, i) =>
    $("demo-recording").add(new Option(`Night ${i + 1} · ${r.name}`, i)),
  );
  $("demo-content").hidden = false;
  render();
} catch (error) {
  $("demo-error").hidden = false;
  $("demo-error").textContent = error.message;
}
$("demo-recording").addEventListener("change", () => {
  recordingIndex = Number($("demo-recording").value);
  offset = 0;
  $("demo-explanation").textContent =
    "Showing the selected recording. Choose a record to inspect its calculation.";
  render();
});
$("demo-filter").addEventListener("change", () => {
  offset = 0;
  render();
});
$("demo-reset").addEventListener("click", () => {
  corrections.clear();
  $("demo-explanation").textContent =
    "Original annotations restored. No changes were written to any service.";
  render();
});
$("demo-correct").addEventListener("click", () => {
  const row = dataset.recordings[recordingIndex].annotations.find(
    (r) => sleepStages.has(r.stage) && !corrections.has(r.id),
  );
  if (row) toggle(row);
});
$("demo-previous").addEventListener("click", () => {
  offset -= 20;
  render();
});
$("demo-next").addEventListener("click", () => {
  offset += 20;
  render();
});

function renderSleepProfile(rows) {
  const svg = $("sleep-profile"),
    width = Math.max(290, svg.parentElement.clientWidth),
    left = 34,
    right = 14,
    top = 25,
    spacing = 27,
    bottom = 196;
  svg.setAttribute("viewBox", `0 0 ${width} 240`);
  svg.replaceChildren();
  const add = (tag, attrs, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (text) n.textContent = text;
    svg.append(n);
    return n;
  };
  const stages = [
      "Sleep stage W",
      "Sleep stage R",
      "Sleep stage 1",
      "Sleep stage 2",
      "Sleep stage 3",
      "Sleep stage 4",
    ],
    end = Math.max(...rows.map((r) => r.start_seconds + r.duration_seconds));
  const x = (t) => left + (t / end) * (width - left - right),
    y = (stage) => top + stages.indexOf(stage) * spacing;
  stages.forEach((stage) => {
    add("line", {
      x1: left,
      x2: width - right,
      y1: y(stage),
      y2: y(stage),
      stroke: "#d8dde0",
    });
    add(
      "text",
      { x: 12, y: y(stage) + 4, fill: "#616b73", "font-size": 11 },
      stage.slice(-1),
    );
  });
  let previous = null;
  for (const row of rows) {
    if (!stages.includes(row.stage)) {
      previous = null;
      continue;
    }
    const stage = annotationStage(row),
      changed = corrections.has(row.id),
      start = x(row.start_seconds),
      finish = x(row.start_seconds + row.duration_seconds);
    if (previous && previous.end === row.start_seconds)
      add("line", {
        x1: start,
        x2: start,
        y1: previous.y,
        y2: y(stage),
        stroke: "#aabac5",
        "stroke-width": 1,
      });
    if (changed)
      add("line", {
        x1: start,
        x2: finish,
        y1: y(row.stage),
        y2: y(row.stage),
        stroke: "#8194a2",
        "stroke-dasharray": "2 2",
        "stroke-width": 2,
      });
    const line = add("line", {
      x1: start,
      x2: finish,
      y1: y(stage),
      y2: y(stage),
      stroke: changed ? "#a3483d" : "#43596b",
      "stroke-width": 3,
    });
    const title = document.createElementNS(
      "http://www.w3.org/2000/svg",
      "title",
    );
    title.textContent = `${elapsed(row.start_seconds)} · ${stage} · ${row.duration_seconds / 60} minutes`;
    line.append(title);
    previous = { end: row.start_seconds + row.duration_seconds, y: y(stage) };
  }
  for (let i = 0; i <= 4; i++)
    add(
      "text",
      {
        x: x((end * i) / 4),
        y: bottom + 19,
        "text-anchor": i === 0 ? "start" : i === 4 ? "end" : "middle",
        fill: "#616b73",
        "font-size": 11,
      },
      elapsed((end * i) / 4),
    );
}
window.addEventListener("resize", () => {
  if (dataset)
    renderSleepProfile(dataset.recordings[recordingIndex].annotations);
});

createJourney(document.getElementById("health-journey"), {
  synthetic: true,
}).update(demoJourney());
