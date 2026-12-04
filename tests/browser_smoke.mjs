// Optional browser acceptance test. Run only against a disposable test database.
import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const token = process.env.SOMAFOLD_TEST_TOKEN;
if (!token) throw new Error("SOMAFOLD_TEST_TOKEN is required");
const browser = await chromium.launch({
  headless: true,
  args: ["--disable-gpu"],
  ...(process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : {}),
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1050 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
try {
  const base = process.env.SOMAFOLD_TEST_URL || "http://127.0.0.1:18765";
  const output = process.env.SOMAFOLD_TEST_SCREENSHOT_DIR || "docs/screenshots";
  await mkdir(output, { recursive: true });
  await page.goto(base);
  await page.locator('[data-mode="missing"]').click();
  await page.waitForFunction(
    () => document.querySelector("#example-days").textContent === "6 of 7",
  );
  await page.locator('[data-mode="corrected"]').click();
  await page.waitForFunction(() =>
    document.querySelector("#example-status").textContent.includes("6.2"),
  );
  await page.locator('[data-mode="complete"]').click();
  await page.screenshot({
    path: `${output}/website-desktop.png`,
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 740 });
  await page.evaluate(
    () =>
      new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))),
  );
  await page.screenshot({
    path: `${output}/website-mobile.png`,
    fullPage: false,
  });
  await page.locator("#evidence").scrollIntoViewIfNeeded();
  await page.screenshot({
    path: `${output}/website-mobile-evidence.png`,
    fullPage: false,
  });
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw new Error("Website overflows");
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.goto(base + "/guide");
  await page.getByRole("heading", { name: "A service you control." }).waitFor();
  await page.goto(base + "/workspace");
  await page.locator("#token").fill(token);
  await page.locator("#login-form button").click();
  await page.locator("#workspace").waitFor({ state: "visible" });
  await page.locator('#app-nav a[href="#connections"]').click();
  await page.locator("#source-form input").fill("Browser synthetic fixture");
  await page.locator("#source-form select").selectOption("synthetic");
  await page.locator("#source-form button").click();
  await page
    .locator("#sources strong")
    .filter({ hasText: "Browser synthetic fixture" })
    .waitFor();
  await page.locator("#demo").click();
  await page.locator("#preview").click();
  await page.locator("#commit").waitFor({ state: "visible" });
  await page.locator("#commit").click();
  await page.waitForFunction(
    () => document.querySelector("#records").children.length === 28,
  );
  await page.locator('#app-nav a[href="#insights"]').click();
  await page.locator("#summary").click();
  await page.waitForFunction(() =>
    document.querySelector("#answer").textContent.includes("7"),
  );
  await page.locator('#app-nav a[href="#timeline"]').click();
  await page.locator("#records button").first().click();
  const current = JSON.parse(await page.locator("#edit-data").inputValue());
  current.event_start = new Date(
    new Date(current.event_end).getTime() - 8 * 3600000,
  ).toISOString();
  await page.locator("#edit-data").fill(JSON.stringify(current));
  await page
    .locator("#edit-reason")
    .fill("Synthetic correction acceptance test");
  await page.locator("#edit-form button.primary").click();
  await page.waitForFunction(() => !document.querySelector("#editor").open);
  await page.waitForFunction(() =>
    document.querySelector("#records").textContent.includes("Your correction"),
  );
  await page.locator('#app-nav a[href="#insights"]').click();
  await page.locator("#weekly").click();
  await page.waitForFunction(() =>
    document.querySelector("#answer").textContent.includes("Your last 7 days"),
  );
  await page
    .locator("#action-form input[name=title]")
    .fill("Synthetic test action");
  const future = new Date(Date.now() + 3600000);
  const local = new Date(future.getTime() - future.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
  await page.locator("#action-form input[name=due]").fill(local);
  await page.locator("#action-form button").click();
  await page
    .getByRole("button", { name: "Confirm action", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Mark complete", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Add reflection", exact: true })
    .waitFor();
  await page.locator('#app-nav a[href="#settings"]').click();
  const download = page.waitForEvent("download");
  await page.locator("#export").click();
  const downloaded = await download;
  if (downloaded.suggestedFilename() !== "somafold.json")
    throw new Error("Unexpected download");
  if (process.env.SOMAFOLD_TEST_PRODUCT === "1") {
    await page.locator('#app-nav a[href="#overview"]').click();
    await page.locator("#product-panel").waitFor({ state: "visible" });
    await page.locator("#checkin-energy").selectOption("4");
    await page.locator("#checkin-note").fill("Synthetic browser check-in");
    await page.locator("#personal-checkin button").click();
    await page.waitForFunction(() =>
      document
        .querySelector("#checkin-status")
        .textContent.includes("Check-in saved"),
    );
    await page.waitForFunction(() =>
      document.querySelector("#records").textContent.includes("Energy"),
    );
  }
  await page.locator('#app-nav a[href="#overview"]').click();
  await page.locator("#message").waitFor({ state: "hidden" });
  await page.screenshot({ path: `${output}/desktop.png`, fullPage: true });
  await page.setViewportSize({ width: 390, height: 740 });
  await page.evaluate(
    () =>
      new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))),
  );
  await page.screenshot({ path: `${output}/mobile.png`, fullPage: false });
  await page.locator("#trend-panel").scrollIntoViewIfNeeded();
  await page.screenshot({
    path: `${output}/mobile-evidence.png`,
    fullPage: false,
  });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  if (overflow) throw new Error("Mobile layout overflows horizontally");
  await page.locator('#app-nav a[href="#settings"]').click();
  page.once("dialog", (dialog) => dialog.accept());
  await page.locator("#delete").click();
  await page.waitForFunction(
    () => document.querySelector("#records").children.length === 0,
  );
  if (errors.length) throw new Error(errors.join("\n"));
  console.log(
    "Browser PASS: login, source, preview, import, summary, correction, weekly report, action confirmation/completion, export, deletion, desktop/mobile.",
  );
} finally {
  await browser.close();
}
