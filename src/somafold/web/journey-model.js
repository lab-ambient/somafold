export const metricInfo = {
  "sleep.interval": ["Sleep", "hours"],
  "activity.steps": ["Activity", "steps"],
  "heart.resting_rate": ["Resting heart rate", "bpm"],
  "heart.hrv_rmssd": ["HRV · RMSSD", "ms"],
  "heart.hrv_sdnn": ["HRV · SDNN", "ms"],
  "diary.energy": ["Energy", "/ 5"],
};
export function shiftDate(date, amount) {
  const d = new Date(date + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + amount);
  return d.toISOString().slice(0, 10);
}
export function calendar(end, length = 14) {
  return Array.from({ length }, (_, i) => shiftDate(end, i - length + 1));
}
export function valueOn(metric, date) {
  const value = metric?.daily?.find((d) => d.date === date)?.value;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}
export function median(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b),
    n = sorted.length;
  return n % 2 ? sorted[(n - 1) / 2] : (sorted[n / 2 - 1] + sorted[n / 2]) / 2;
}
export function compareWeeks(metric, end) {
  const days = calendar(end),
    prior = days
      .slice(0, 7)
      .map((d) => valueOn(metric, d))
      .filter((v) => v !== null),
    recent = days
      .slice(7)
      .map((d) => valueOn(metric, d))
      .filter((v) => v !== null);
  return {
    prior: median(prior),
    recent: median(recent),
    priorCount: prior.length,
    recentCount: recent.length,
    delta:
      prior.length === 7 && recent.length === 7
        ? median(recent) - median(prior)
        : null,
  };
}
export function demoJourney() {
  const wave = [
    0, 0.3, -0.2, 0.5, -0.1, 0.1, -0.4, 0.2, -0.3, 0.4, 0, -0.2, 0.3, -0.1,
  ];
  const configs = [
    ["sleep.interval", 7.1, 0.8],
    ["activity.steps", 7200, 4500],
    ["heart.resting_rate", 61, 8],
    ["heart.hrv_rmssd", 42, 18],
    ["diary.energy", 3, 3],
  ];
  return {
    status: "ready",
    warnings: ["synthetic_data_present"],
    metrics: configs.map(([metric_key, base, scale], m) => ({
      metric_key,
      daily: calendar("2026-06-28", 28).flatMap((date, i) => {
        if ((m === 1 && i === 20) || (m === 3 && i === 24)) return [];
        let value =
          base +
          wave[(i + m * 3) % 14] * scale +
          (i >= 14 ? [0.25, 600, -1, 2, 0][m] : 0);
        if (m === 4) value = Math.max(1, Math.min(5, Math.round(value)));
        else
          value = Math.round(value * (m === 1 ? 1 : 10)) / (m === 1 ? 1 : 10);
        return [{ date, value }];
      }),
    })),
  };
}
