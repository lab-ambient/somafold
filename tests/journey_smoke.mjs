import assert from "node:assert/strict";
export async function checkJourney(
  page,
  rootSelector,
  { empty = false, screenshotPrefix } = {},
) {
  const root = page.locator(rootSelector);
  await root.locator(".journey-heading").waitFor();
  if (empty) {
    assert(await root.locator(".journey-empty").isVisible());
    assert(await root.locator(".journey-frame").isHidden());
    assert.equal(await root.locator(".journey-inspector").textContent(), "");
    return;
  }
  await root.locator(".journey-frame").waitFor({ state: "visible" });
  const range = root.locator("input[type=range]");
  await range.focus();
  await page.keyboard.press("Home");
  const first = await root.locator("output").textContent();
  await page.keyboard.press("End");
  assert.notEqual(await root.locator("output").textContent(), first);
  const comparison = root.getByRole("button", {
    name: "Compare weeks",
    exact: true,
  });
  await comparison.click();
  assert.equal(await comparison.getAttribute("aria-pressed"), "true");
  assert.equal(await range.getAttribute("min"), "7");
  if (
    await root
      .getByRole("button", { name: "Hold for previous week", exact: true })
      .count()
  ) {
    const hold = root.locator(".journey-controls > button").last();
    await hold.focus();
    await page.keyboard.down("Space");
    assert.equal(await hold.textContent(), "Previous week");
    await page.keyboard.up("Space");
    assert.equal(await hold.textContent(), "Hold for previous week");
  }
  await root.locator(".journey-metrics button").last().click();
  assert.equal(
    await root
      .locator(".journey-metrics button")
      .last()
      .getAttribute("aria-pressed"),
    "true",
  );
  await comparison.click();
  assert.equal(await range.getAttribute("min"), "0");
  if (screenshotPrefix) {
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 1050 });
      await root.evaluate((n) => n.scrollIntoView({ block: "start" }));
      await page.waitForTimeout(200);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        `Journey overflow at ${width}`,
      );
      if (width !== 320)
        await root.screenshot({ path: `${screenshotPrefix}-${width}.png` });
    }
    await page.setViewportSize({ width: 1440, height: 1050 });
  }
}
