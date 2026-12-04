import assert from "node:assert/strict";
export async function checkValidation(page, output) {
  await page.locator('.site-header a[href*="validation"]').click();
  await page.locator("#validation-content").waitFor({ state: "visible" });
  assert.equal(await page.locator("[data-evaluation-metric]").count(), 7);
  for (const [key, count] of [
    ["activity.steps", "4,777"],
    ["heart.resting_rate", "4,462"],
    ["heart.hrv_sdnn", "40"],
    ["heart.hrv_rmssd", "2,515"],
    ["diary.energy", "7"],
  ]) {
    await page.locator(`[data-evaluation-metric="${key}"]`).click();
    assert.equal(await page.locator("#validation-count").textContent(), count);
  }
  assert.match(
    await page.locator("#validation-kind").textContent(),
    /Synthetic/i,
  );
  await page.locator("#validation-play").click();
  await page.waitForFunction(
    () =>
      document.querySelector("#validation-position").textContent !== "1 / 7",
  );
  await page.locator("#validation-play").click();
  assert.equal(
    await page.locator("#validation-play").getAttribute("aria-pressed"),
    "false",
  );
  await page.locator("#validation-case").focus();
  await page.keyboard.press("End");
  assert.equal(
    await page.locator("#validation-position").textContent(),
    "7 / 7",
  );
  await page.locator('[data-evaluation-metric="diary.note"]').click();
  assert.equal(await page.locator("#validation-play").isDisabled(), true);
  assert.match(
    await page.locator("#validation-error").textContent(),
    /Not a numeric/,
  );
  await page.locator('[data-evaluation-metric="activity.steps"]').click();
  for (const width of [1440, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 1050 });
    await page.evaluate(
      () =>
        new Promise((r) =>
          requestAnimationFrame(() => requestAnimationFrame(r)),
        ),
    );
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      true,
      `Overflow at ${width}`,
    );
    await page.waitForTimeout(250);
    if (output && [1440, 390].includes(width)) {
      await page.locator("#validation").evaluate((n) => n.scrollIntoView());
      await page.screenshot({ path: `${output}/validation-${width}.png` });
    }
  }
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.locator('.site-header a[href*="compatibility"]').click();
  await page.locator('[data-provider="android"]').click();
  assert.match(
    await page.locator("#compatibility-detail").textContent(),
    /RMSSD/,
  );
  await page.locator('[data-provider="files"]').click();
  assert.match(
    await page.locator("#compatibility-detail").textContent(),
    /journal/,
  );
  await page.locator('[data-provider="apple"]').click();
  for (const img of await page.locator(".compatibility-provider img").all()) {
    assert.equal(
      await img.evaluate((n) => n.complete && n.naturalWidth > 0),
      true,
    );
  }

  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1050 });
    await page.evaluate(
      () =>
        new Promise((r) =>
          requestAnimationFrame(() => requestAnimationFrame(r)),
        ),
    );
    if (output)
      await page.screenshot({ path: `${output}/compatibility-${width}.png` });
  }
  await page.setViewportSize({ width: 1440, height: 1050 });
}
