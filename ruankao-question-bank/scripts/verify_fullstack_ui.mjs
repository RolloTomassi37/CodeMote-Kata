import assert from "node:assert/strict";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require(
  "C:/Users/极客/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.pnpm/playwright@1.61.1/node_modules/playwright"
);
const fs = require("node:fs");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outputDir = path.join(root, "output");
const readOnly = process.env.READ_ONLY === "1";
fs.mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch({ headless: true, executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe" });
const errors = [];
const failedRequests = [];

const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
desktop.on("pageerror", (error) => errors.push(error.message));
desktop.on("requestfailed", (request) => failedRequests.push(`${request.method()} ${request.url()}`));
await desktop.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
assert.equal(await desktop.title(), "系统架构设计师题库");
await desktop.locator(".option").first().waitFor();
assert.equal(await desktop.locator(".option").count(), 4);
assert.match(await desktop.locator(".banner-count strong").innerText(), /^1 \/ 39$/);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-desktop.png"), fullPage: true });

if (!readOnly) {
  await desktop.locator(".option").first().click();
  await desktop.getByRole("button", { name: "确认答案" }).click();
  await desktop.locator(".answer-panel").waitFor();
  assert.equal(await desktop.locator(".rating-button").count(), 4);
  await desktop.getByRole("button", { name: /良好/ }).click();
  await desktop.getByText("2 / 39", { exact: true }).first().waitFor();
  await desktop.getByRole("button", { name: "收藏本题" }).click();
}
await desktop.getByRole("button", { name: "版本记录" }).click();
await desktop.getByRole("heading", { name: "版本记录" }).waitFor();
assert.equal(await desktop.locator(".version-entry").count(), 3);
assert.equal(await desktop.locator(".version-entry").first().getByText("v0.3.0").count(), 1);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-versions.png"), fullPage: true });

const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
mobile.on("pageerror", (error) => errors.push(error.message));
mobile.on("requestfailed", (request) => failedRequests.push(`${request.method()} ${request.url()}`));
await mobile.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
await mobile.locator(".option").first().waitFor();
assert.equal(await mobile.locator(".option").count(), 4);
const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(overflow <= 1, `mobile horizontal overflow: ${overflow}px`);
const actionBox = await mobile.locator(".question-actions").boundingBox();
assert.ok(actionBox && actionBox.y >= 700 && actionBox.y + actionBox.height <= 845, "mobile action bar is not pinned to viewport bottom");
await mobile.screenshot({ path: path.join(outputDir, "fullstack-mobile.png") });

await browser.close();
assert.deepEqual(errors, []);
assert.deepEqual(failedRequests, []);
console.log(JSON.stringify({
  desktop: path.join(outputDir, "fullstack-desktop.png"),
  mobile: path.join(outputDir, "fullstack-mobile.png"),
  versions: path.join(outputDir, "fullstack-versions.png"),
  mobileHorizontalOverflow: overflow,
  pageErrors: errors,
  failedRequests,
}, null, 2));
