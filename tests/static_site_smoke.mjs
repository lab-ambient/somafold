import { checkJourney } from "./journey_smoke.mjs";
import { checkValidation } from "./validation_smoke.mjs";
// Verify exported site under a repository subpath, including same-origin links.
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const server = spawn(
  "python3",
  ["-m", "http.server", "18767", "--bind", "127.0.0.1", "--directory", "dist"],
  { stdio: "ignore" },
);
let browser;
try {
  for (let n = 0; n < 40; n++) {
    try {
      if ((await fetch("http://127.0.0.1:18767/site/")).ok) break;
    } catch {}
    await sleep(100);
  }
  browser = await chromium.launch({
    headless: true,
    args: ["--disable-gpu"],
    ...(process.env.CHROMIUM_PATH
      ? { executablePath: process.env.CHROMIUM_PATH }
      : {}),
  });
  const page = await browser.newPage();
  const failures = [];
  page.on("response", (r) => {
    if (r.status() >= 400) failures.push(`${r.status()} ${r.url()}`);
  });
  page.on("pageerror", (e) => failures.push(e.message));
  await page.goto("http://127.0.0.1:18767/site/");
  await checkJourney(page, "#home-journey");
  await page
    .getByRole("link", { name: "Open the full interactive experience" })
    .click();
  if (!page.url().endsWith("/site/demo.html#health-journey"))
    throw new Error("Home preview must open the exported full demo");
  await page.locator("#health-journey .journey-heading").waitFor();
  await checkValidation(page);
  await page.goto("http://127.0.0.1:18767/site/validation.html");
  await page.locator("[data-mode=missing]").click();
  await page.waitForFunction(
    () => document.querySelector("#example-days").textContent === "6 of 7",
  );
  const links = await page
    .locator("a[href]")
    .evaluateAll((nodes) => nodes.map((n) => n.href));
  for (const link of links) {
    const url = new URL(link);
    if (url.origin !== "http://127.0.0.1:18767") continue;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Broken link: ${url}`);
    if (url.hash) {
      const text = await response.text();
      if (!text.includes(`id="${url.hash.slice(1)}"`))
        throw new Error(`Missing anchor: ${url}`);
    }
  }
  await page.goto("http://127.0.0.1:18767/site/guide.html");
  await page.getByRole("heading", { name: "A service you control." }).waitFor();
  await page.goto("http://127.0.0.1:18767/site/demo.html");
  await checkJourney(page, "#health-journey");
  await page.locator("#demo-content").waitFor({ state: "visible" });
  await page.locator("#demo-correct").click();
  await page.waitForFunction(() =>
    document.querySelector("#demo-change").textContent.includes("fewer"),
  );
  if (failures.length) throw new Error(failures.join("\n"));
  console.log(
    "Static site PASS: subpath assets, fonts, interaction, guide and link anchors.",
  );
} finally {
  if (browser) await browser.close();
  server.kill();
}
