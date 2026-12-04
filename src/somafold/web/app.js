import { createJourney } from "/assets/journey.js";
import { evidenceChart } from "/assets/charts.js";
const $ = (id) => document.getElementById(id);
const healthJourney = createJourney($("workspace-journey"));
let token = sessionStorage.getItem("somafold-token") || "",
  sources = [],
  records = [],
  editing = null,
  importId = null,
  offset = 0,
  timer;
const labels = {
  "sleep.interval": "Sleep duration",
  "activity.steps": "Steps",
  "heart.resting_rate": "Resting heart rate",
  "heart.hrv_sdnn": "HRV · SDNN",
  "heart.hrv_rmssd": "HRV · RMSSD",
  "diary.energy": "Energy",
  "diary.note": "Journal",
};
const units = {
  hours: "hrs",
  count: "steps",
  bpm: "bpm",
  ms: "ms",
  ordinal_1_5: "/ 5",
};
const statuses = {
  ready: "Ready to compare",
  insufficient_data: "Building your baseline",
  stale: "Records changed · recalculating",
  recomputing: "Recalculating",
  queued: "Queued",
  proposed: "Awaiting confirmation",
  confirmed: "Confirmed",
  paused: "Paused",
  needs_reconfirmation: "Review and confirm again",
  completed: "Completed",
  cancelled: "Cancelled",
  expired: "Expired",
};
const pageTitles = {
  overview: "The bigger picture.",
  connections: "Make the connections.",
  timeline: "Your record, over time.",
  insights: "Room for reflection.",
  settings: "On your terms.",
};
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function notice(message) {
  $("message").textContent = message;
  $("message").hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => ($("message").hidden = true), 7000);
}
async function guard(fn, b) {
  if (b) b.disabled = true;
  try {
    await fn();
  } catch (error) {
    notice(error.message);
  } finally {
    if (b) b.disabled = false;
  }
}
function on(id, event, fn) {
  $(id).addEventListener(event, (e) => {
    e.preventDefault();
    guard(
      () => fn(e),
      e.submitter ||
        (e.currentTarget.tagName === "BUTTON" ? e.currentTarget : null),
    );
  });
}
function button(text, fn) {
  const b = el("button", text);
  b.type = "button";
  b.addEventListener("click", () => guard(fn, b));
  return b;
}
async function api(path, method = "GET", body, headers = {}) {
  const response = await fetch(path, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(method === "GET" ? {} : { "Idempotency-Key": crypto.randomUUID() }),
      ...headers,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      result.error?.message ||
        `Request failed (${response.status}). Please try again.`,
    );
  return result;
}
function navigate(id) {
  if (!pageTitles[id]) id = "overview";
  for (const key of Object.keys(pageTitles)) $(key).hidden = key !== id;
  document.querySelectorAll("#app-nav a").forEach((a) => {
    if (a.hash === "#" + id) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("page-title").textContent = pageTitles[id];
  if (location.hash !== "#" + id) history.replaceState(null, "", "#" + id);
  window.scrollTo({ top: 0 });
  if (id === "overview" && currentTrend)
    requestAnimationFrame(() => renderTrend(currentTrend));
}
window.addEventListener("hashchange", () => navigate(location.hash.slice(1)));
document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href^="#"]');
  if (a && pageTitles[a.hash.slice(1)]) {
    e.preventDefault();
    navigate(a.hash.slice(1));
  }
});
function showWorkspace() {
  $("login").hidden = true;
  $("workspace").hidden = false;
  navigate(location.hash.slice(1) || "overview");
  $("today-label").textContent = new Date().toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
  });
}
function number(n) {
  return n === null || n === undefined
    ? "—"
    : Number(n.toFixed(2)).toLocaleString("en-US");
}
function date(value) {
  return new Date(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
async function refresh() {
  const filter = $("record-filter").value;
  const [profile, state, list, data, actions, jobs, notifications] =
    await Promise.all(
      [
        "/v1/me",
        "/v1/state",
        "/v1/sources",
        `/v1/observations?limit=30&offset=${offset}${filter ? "&metric_key=" + encodeURIComponent(filter) : ""}`,
        "/v1/actions",
        "/v1/jobs",
        "/v1/notifications",
      ].map((p) => api(p)),
    );
  $("timezone").value = profile.timezone;
  $("state-label").textContent =
    `${statuses[state.status] || state.status} · ${profile.timezone}`;
  renderMetrics(state);
  healthJourney.update(state);
  sources = list;
  renderOnboarding(profile, state, list, data.total);
  renderSources();
  records = data.items;
  renderRecords(data.total);
  renderActions(actions);
  $("jobs").textContent = JSON.stringify(
    jobs.map((j) => ({
      kind: j.kind,
      status: j.status,
      attempts: j.attempts,
      error: j.error,
    })),
    null,
    2,
  );
  renderNotifications(notifications);
  window.dispatchEvent(new Event("somafold:updated"));
}
function renderNotifications(notifications) {
  $("notifications").replaceChildren(
    ...notifications.map((n) => el("p", `Reminder: ${n.title}`, "surface")),
  );
}
async function evidence(id) {
  $("evidence-data").textContent = JSON.stringify(
    await api(`/v1/evidence/${id}`),
    null,
    2,
  );
  $("evidence-dialog").showModal();
}
function renderMetrics(state) {
  $("metrics").replaceChildren();
  for (const metric of state.metrics) {
    const card = el("article", undefined, "metric");
    card.append(el("h3", labels[metric.metric_key] || metric.metric_key));
    const value = el("div", number(metric.recent_median), "value");
    value.append(el("small", " " + (units[metric.unit] || metric.unit)));
    card.append(
      value,
      el(
        "p",
        `${metric.recent_valid_days} recorded days in the last 7`,
        "muted",
      ),
    );
    card.append(
      el(
        "p",
        metric.difference === null
          ? "More history needed for a baseline"
          : `${metric.difference >= 0 ? "+" : ""}${number(metric.difference)} ${units[metric.unit] || metric.unit} from your baseline`,
      ),
    );
    card.append(button("See the evidence", () => evidence(metric.evidence_id)));
    $("metrics").append(card);
  }
  if (!state.metrics.length) {
    const empty = el("div", undefined, "empty-state");
    empty.append(
      el("h3", "Every pattern starts with a record."),
      el(
        "p",
        "Connect a source, import a file, or try a clearly labeled synthetic example. Your own baseline will take shape over time.",
      ),
      button("Add your first source", () => navigate("connections")),
    );
    $("metrics").append(empty);
  }
  const warningLabels = {
    synthetic_data_present: "Synthetic example data",
    synthetic_excluded_from_real_metric:
      "Example data excluded from real measurements",
    quality_unknown_present: "Some records have unknown measurement quality",
    multiple_sources_selected_by_priority:
      "Overlapping sources resolved by your preference",
    device_or_algorithm_change_segmented:
      "Device or algorithm changes are kept separate",
    overlapping_steps_day_excluded:
      "Days with overlapping step intervals excluded",
    cross_day_steps_need_source_split:
      "Cross-day step counts need splitting by their source",
    future_observations_excluded: "Future records excluded",
    flagged_observations_excluded: "Flagged records excluded",
    sleep_awake_overlap_subtracted:
      "Explicit awake intervals removed from sleep duration",
    sleep_conflict_session_excluded: "Conflicting sleep sessions excluded",
  };
  $("warnings").textContent = (state.warnings || [])
    .map((w) => warningLabels[w] || w)
    .join(" · ");
  renderTrend(
    state.metrics.find((m) => m.metric_key === "sleep.interval") ||
      state.metrics[0],
  );
}
let currentTrend;
function renderTrend(metric) {
  currentTrend = metric;
  const original = metric?.daily || [];
  $("trend-panel").hidden = !original.length;
  if (!original.length) return;
  $("trend-title").textContent = labels[metric.metric_key] || metric.metric_key;
  // Preserve calendar spacing: missing days remain visible, never compressed or filled.
  const end = original.at(-1).date,
    byDate = new Map(original.map((d) => [d.date, d.value]));
  const data = Array.from({ length: 14 }, (_, i) => {
    const day = new Date(end + "T00:00:00Z");
    day.setUTCDate(day.getUTCDate() - 13 + i);
    const date = day.toISOString().slice(0, 10);
    return { label: date.slice(5), value: byDate.get(date) ?? null };
  });
  let svg = $("trend-chart").querySelector("svg");
  if (!svg) {
    svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    $("trend-chart").replaceChildren(svg);
  }
  evidenceChart(svg, data, {
    unit: units[metric.unit] || metric.unit,
    baseline: metric.baseline_median ?? null,
    label: $("trend-title").textContent + " · most recent 14 calendar days",
  });
}
window.addEventListener("resize", () => {
  if (!$("overview").hidden) renderTrend(currentTrend);
});

function renderSources() {
  const selected = $("import-source").value,
    deleting = $("delete-scope").value;
  $("sources").replaceChildren();
  $("import-source").replaceChildren();
  $("delete-scope").replaceChildren(new Option("All health records", ""));
  for (const source of sources) {
    if (source.status === "active")
      $("import-source").add(new Option(source.name, source.id));
    $("delete-scope").add(new Option(source.name, source.id));
    const item = el("div", undefined, "list-item");
    item.append(
      el("strong", source.name),
      el(
        "p",
        `${source.kind} · ${source.status}${source.priority === 0 ? " · Preferred" : ""}`,
        "muted small",
      ),
    );
    const buttons = el("div", undefined, "button-row");
    buttons.append(
      button(source.status === "active" ? "Pause" : "Enable", async () => {
        await api(`/v1/sources/${source.id}`, "PATCH", {
          status: source.status === "active" ? "paused" : "active",
        });
        await refresh();
      }),
    );
    if (source.status === "active")
      buttons.append(
        button("Connector token", async () => {
          const result = await api(`/v1/sources/${source.id}/token`, "POST");
          $("source-secret").textContent =
            `This replaces the previous token. Store it securely; it is shown only once.\n\nSource ID: ${result.source_id}\nToken: ${result.token}\nScope: this source only`;
          $("source-secret").hidden = false;
        }),
      );
    buttons.append(
      button("Prefer this source", async () => {
        await api(`/v1/sources/${source.id}`, "PATCH", { priority: 0 });
        await refresh();
      }),
    );
    item.append(buttons);
    $("sources").append(item);
  }
  if (!sources.length)
    $("sources").append(
      el("p", "No sources yet. Create one to begin.", "help"),
    );
  if ([...$("import-source").options].some((o) => o.value === selected))
    $("import-source").value = selected;
  if ([...$("delete-scope").options].some((o) => o.value === deleting))
    $("delete-scope").value = deleting;
}
function renderRecords(total) {
  $("record-count").textContent = total
    ? `${offset + 1}–${Math.min(offset + 30, total)} of ${total} records`
    : "0 records";
  $("previous").disabled = offset === 0;
  $("next").disabled = offset + 30 >= total;
  $("records").replaceChildren();
  $("records-empty").hidden = total > 0;
  for (const record of records) {
    const data = record.override || record.data,
      tr = el("tr");
    const value =
      data.metric_key === "sleep.interval"
        ? `${data.category} · ${((new Date(data.event_end) - new Date(data.event_start)) / 3600000).toFixed(2)} hrs`
        : typeof data.value === "number"
          ? `${number(data.value)} ${units[data.unit] || data.unit || ""}`
          : (data.value ?? "Missing");
    for (const text of [
      date(data.event_start),
      labels[data.metric_key] || data.metric_key,
      value,
      record.override
        ? "Your correction"
        : data.origin_kind.replaceAll("_", " "),
      String(record.revision),
    ])
      tr.append(el("td", text));
    const cell = el("td");
    cell.append(
      button("Correct", () => {
        editing = record;
        $("edit-data").value = JSON.stringify(
          { ...data, origin_kind: "self_report" },
          null,
          2,
        );
        $("edit-reason").value = "";
        $("editor").showModal();
      }),
    );
    tr.append(cell);
    $("records").append(tr);
  }
}
function renderActions(actions) {
  $("actions").replaceChildren();
  if (!actions.length)
    $("actions").append(
      el(
        "p",
        "No actions yet. Start with something small and specific.",
        "help",
      ),
    );
  for (const action of actions) {
    const item = el("div", undefined, "list-item");
    item.append(
      el("strong", action.title),
      el(
        "p",
        `${statuses[action.status] || action.status} · ${date(action.due_at)}`,
        "muted small",
      ),
    );
    const buttons = el("div", undefined, "button-row");
    const update = async (status) => {
      await api(
        `/v1/actions/${action.id}`,
        "PATCH",
        { status },
        { "If-Match": String(action.version) },
      );
      await refresh();
    };
    if (["proposed", "paused", "needs_reconfirmation"].includes(action.status))
      buttons.append(button("Confirm action", () => update("confirmed")));
    if (action.status === "confirmed")
      buttons.append(
        button("Mark complete", () => update("completed")),
        button("Pause", () => update("paused")),
      );
    if (
      ["proposed", "confirmed", "paused", "needs_reconfirmation"].includes(
        action.status,
      )
    )
      buttons.append(button("Cancel", () => update("cancelled")));
    if (action.status === "completed")
      buttons.append(
        button("Add reflection", async () => {
          const note = prompt(
            "How did it go? This is a personal reflection, not evidence of a causal effect.",
          );
          if (note) {
            await api(`/v1/actions/${action.id}/outcomes`, "POST", { note });
            notice("Reflection saved.");
          }
        }),
      );
    item.append(buttons);
    $("actions").append(item);
  }
}
async function poll(receipt) {
  for (let i = 0; i < 60; i++) {
    const result = await api(receipt.status_url);
    if (["valid", "ready", "succeeded"].includes(result.status)) return result;
    if (["failed", "stale", "superseded"].includes(result.status))
      throw new Error(
        "The task failed or its records changed. Generate it again.",
      );
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("Still processing. Check the background jobs and worker.");
}
function showAnswer(result, heading = "") {
  const answer = $("answer");
  answer.textContent =
    heading + (result.text || "") + "\n\n" + (result.limitations || "");
  $("answer-evidence").replaceChildren();
  for (const [i, claim] of (result.claims || []).entries())
    for (const id of claim.evidence_ids)
      $("answer-evidence").append(
        button(`Evidence ${i + 1}`, () => evidence(id)),
      );
}
on("login-form", "submit", async () => {
  token = $("token").value.trim();
  await api("/v1/me");
  sessionStorage.setItem("somafold-token", token);
  $("token").value = "";
  showWorkspace();
  await refresh();
});
on("logout", "click", async () => {
  try {
    await api("/v1/session/logout", "POST");
  } catch {}
  sessionStorage.removeItem("somafold-token");
  location.reload();
});
on("refresh", "click", refresh);
on("record-filter", "change", async () => {
  offset = 0;
  await refresh();
});
on("source-form", "submit", async (e) => {
  const form = new FormData(e.target);
  await api("/v1/sources", "POST", {
    name: form.get("name"),
    kind: form.get("kind"),
  });
  e.target.reset();
  await refresh();
  notice("Source created. Choose it as your import destination.");
});
on("timezone-form", "submit", async () => {
  await api("/v1/me", "PATCH", { timezone: $("timezone").value });
  notice("Time zone saved. Your records are being recalculated.");
  await refresh();
});
on("preview", "click", async () => {
  const source_id = $("import-source").value;
  if (!source_id)
    throw new Error("Create an active source before importing records.");
  const file = $("import-file").files[0];
  if (file && file.size > 1_500_000)
    throw new Error(
      "Split this file into smaller batches (up to 1.5 MB and 1,000 supported observations).",
    );
  const content = file ? await file.text() : $("import-data").value;
  const result = await api(
    `/v1/adapters/${$("adapter").value}/preview`,
    "POST",
    { source_id, content, timezone: $("timezone").value || "UTC" },
  );
  importId = result.id;
  $("import-result").textContent = JSON.stringify(
    { ...result, observations: result.observations?.slice(0, 10) },
    null,
    2,
  );
  $("import-details").hidden = false;
  $("commit").hidden = result.status !== "validated";
  const skipped = Object.values(result.skipped_types || {}).reduce(
    (a, b) => a + b,
    0,
  );
  $("import-feedback").textContent =
    result.status === "validated"
      ? `${result.supported_observations} observations ready to import.${skipped ? ` ${skipped} unsupported records skipped; inspect the details.` : ""}`
      : `Nothing has been imported. ${result.errors?.length || 0} validation issues. Inspect the details and correct the file.`;
});
on("commit", "click", async () => {
  const result = await api(`/v1/imports/${importId}/commit`, "POST");
  $("commit").hidden = true;
  $("import-feedback").textContent =
    `${result.inserted} observations imported; ${result.duplicates} duplicates skipped.`;
  if (result.job_id)
    await poll({ ...result, status_url: `/v1/jobs/${result.job_id}` });
  await refresh();
  notice("Import complete. Your overview is ready.");
});
on("demo", "click", () => {
  if (
    !sources.some(
      (s) => s.id === $("import-source").value && s.kind === "synthetic",
    )
  )
    throw new Error(
      "Create and select a Synthetic example source first. Example records will not enter a real metric baseline.",
    );
  const rows = [],
    now = new Date();
  for (let n = 1; n <= 28; n++) {
    const end = new Date(
        Date.UTC(
          now.getUTCFullYear(),
          now.getUTCMonth(),
          now.getUTCDate() - n,
          8,
        ),
      ),
      start = new Date(end.getTime() - (7 + (n % 3) * 0.25) * 3600000);
    rows.push({
      source_id: $("import-source").value,
      external_id: `demo-sleep-${end.toISOString().slice(0, 10)}`,
      source_version: "1",
      metric_key: "sleep.interval",
      event_start: start.toISOString(),
      event_end: end.toISOString(),
      timezone: "UTC",
      recorded_at: end.toISOString(),
      origin_kind: "synthetic",
      value: null,
      unit: null,
      category: "asleep",
      quality: "valid",
      device_model: "synthetic-example",
      algorithm_version: "demo-1",
    });
  }
  $("adapter").value = "canonical-json";
  $("import-file").value = "";
  $("import-data").value = JSON.stringify(rows, null, 2);
  $("import-data").closest("details").open = true;
  notice("Example records prepared. Preview and confirm to import them.");
});
on("previous", "click", async () => {
  offset = Math.max(0, offset - 30);
  await refresh();
});
on("next", "click", async () => {
  offset += 30;
  await refresh();
});
on("close-editor", "click", () => $("editor").close());
on("close-evidence", "click", () => $("evidence-dialog").close());
async function revise(replacement) {
  const result = await api(
    `/v1/observations/${editing.id}/revisions`,
    "POST",
    {
      replacement,
      reason: $("edit-reason").value || "Remove manual correction",
    },
    { "If-Match": String(editing.revision) },
  );
  $("editor").close();
  await poll({ ...result, status_url: `/v1/jobs/${result.job_id}` });
  await refresh();
  notice("Correction saved and evidence recalculated.");
}
on("edit-form", "submit", () =>
  revise({ ...JSON.parse($("edit-data").value), origin_kind: "self_report" }),
);
on("restore", "click", () => revise(null));
on("summary", "click", async () =>
  showAnswer(
    await poll(
      await api("/v1/answers", "POST", {
        question: "Summarize my recent records",
      }),
    ),
  ),
);
on("weekly", "click", async () =>
  showAnswer(
    await poll(await api("/v1/reports/weekly", "POST")),
    "Your last 7 days\n\n",
  ),
);
on("action-form", "submit", async (e) => {
  const form = new FormData(e.target);
  await api("/v1/actions", "POST", {
    title: form.get("title"),
    due_at: new Date(form.get("due")).toISOString(),
    schedule_timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  });
  e.target.reset();
  await refresh();
});
on("export", "click", async () => {
  const receipt = await api("/v1/exports", "POST");
  await poll(receipt);
  const payload = await api(`/v1/exports/${receipt.resource_id}/download`);
  const url = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    ),
    link = el("a");
  link.href = url;
  link.download = "somafold.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notice("Your export is ready.");
});
on("delete", "click", async () => {
  if (
    !confirm(
      "Delete the selected records? Derived summaries, reports, exports and staged imports will also be cleared. Deleting all records also removes actions and reflections. Historical backups are managed separately.",
    )
  )
    return;
  const result = await api("/v1/deletion-requests", "POST", {
    confirm: "DELETE",
    source_id: $("delete-scope").value || null,
  });
  $("source-secret").textContent = "";
  $("source-secret").hidden = true;
  $("answer").textContent = "";
  $("answer-evidence").replaceChildren();
  $("import-result").textContent = "";
  $("import-feedback").textContent = "";
  $("import-data").value = "";
  $("import-file").value = "";
  $("commit").hidden = true;
  importId = null;
  offset = 0;
  notice(`${result.removed} records deleted from active storage.`);
  await refresh();
});
if (location.protocol === "file:") $("file-warning").hidden = false;
else if (token)
  guard(async () => {
    await api("/v1/me");
    showWorkspace();
    await refresh();
  });
window.addEventListener("somafold:data-changed", () => guard(refresh));
setInterval(() => {
  if (!$("workspace").hidden && !document.hidden && !$("editor").open)
    guard(async () => renderNotifications(await api("/v1/notifications")));
}, 30000);

function renderOnboarding(profile, state, list, total) {
  const active = list.some((s) => s.status === "active"),
    hasRecords = total > 0 || state.metrics.length > 0;
  $("onboarding").hidden = hasRecords;
  if (hasRecords) return;
  const steps = [
    { done: active, text: "Create a source for your device or file." },
    { done: hasRecords, text: "Preview and confirm your first import." },
    { done: false, text: "Inspect the evidence, then choose an action." },
  ];
  $("onboarding-progress").textContent = active
    ? "Your source is ready. Bring in a few records next."
    : "Start with a file or a device. The public demo stays separate from your own data.";
  $("onboarding-steps").replaceChildren();
  for (const step of steps) {
    const item = el("li", `${step.done ? "Done: " : ""}${step.text}`);
    $("onboarding-steps").append(item);
  }
  $("onboarding-next").textContent = active
    ? "Import your first records"
    : "Connect your first source";
}
on("onboarding-next", "click", () => navigate("connections"));
async function redeemAccessLink() {
  const parameters = new URLSearchParams(location.hash.slice(1));
  const code = parameters.get("access");
  if (!code) return;
  history.replaceState(null, "", location.pathname);
  try {
    const response = await fetch("/v1/access-links/redeem", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    });
    const result = await response.json();
    if (!response.ok)
      throw new Error(
        result.error?.message || "Sign-in failed. Open a new link.",
      );
    token = result.token;
    sessionStorage.setItem("somafold-token", token);
    showWorkspace();
    await refresh();
  } catch (error) {
    notice(error.message);
  }
}
redeemAccessLink();
