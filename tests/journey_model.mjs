import assert from "node:assert/strict";
import {
  calendar,
  shiftDate,
  valueOn,
  compareWeeks,
  demoJourney,
} from "../src/somafold/web/journey-model.js";
assert.equal(shiftDate("2024-03-01", -1), "2024-02-29");
assert.equal(shiftDate("2026-01-01", -1), "2025-12-31");
const days = calendar("2026-06-14");
assert.equal(days.length, 14);
const metric = {
  daily: days.map((date, i) => ({ date, value: i < 7 ? 0 : 10 })),
};
assert.equal(valueOn(metric, days[0]), 0);
assert.equal(valueOn(metric, "2026-05-01"), null);
assert.deepEqual(compareWeeks(metric, days[13]), {
  prior: 0,
  recent: 10,
  priorCount: 7,
  recentCount: 7,
  delta: 10,
});
metric.daily.splice(10, 1);
assert.equal(compareWeeks(metric, days[13]).delta, null);
assert.equal(compareWeeks(metric, days[13]).recentCount, 6);
assert.equal(compareWeeks({ daily: [] }, days[13]).recent, null);
const demo = demoJourney();
assert.deepEqual(demo, demoJourney());
assert.equal(demo.metrics.length, 5);
assert.equal(valueOn(demo.metrics[1], "2026-06-21"), null);
assert.equal(compareWeeks(demo.metrics[0], "2026-06-28").priorCount, 7);
console.log(
  "Journey model PASS: leap/calendar boundaries, measured zero, gaps, complete/partial weeks, deterministic demo.",
);
