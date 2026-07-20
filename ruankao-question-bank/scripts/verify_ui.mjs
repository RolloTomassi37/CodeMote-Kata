import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(
  "C:/Users/极客/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.pnpm/playwright@1.61.1/node_modules/playwright"
);

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const htmlPath = path.join(projectRoot, "web", "index.html");
const outputDir = path.join(projectRoot, "output");
const fs = require("node:fs");
fs.mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch({
  headless: true,
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe"
});

const errors = [];
const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
desktop.on("pageerror", error => errors.push(error.message));
await desktop.goto(pathToFileURL(htmlPath).href, { waitUntil: "load" });

assert.equal(await desktop.title(), "系统架构设计师题库");
assert.equal(await desktop.locator(".option").count(), 4);
assert.equal(await desktop.locator(".badge.memory").count(), 1);

await desktop.locator('.option[data-key="A"]').click();
assert.equal(await desktop.locator('.option[data-key="A"]').getAttribute("class"), "option selected");
await desktop.getByRole("button", { name: "确认答案" }).click();
assert.equal(await desktop.locator("#answerPanel").getAttribute("class"), "answer-panel visible");
assert.equal(await desktop.locator(".rating-button").count(), 4);
assert.equal(await desktop.locator("#ratingActions").getAttribute("class"), "rating-actions visible");
await desktop.locator('.rating-button[data-rating="good"]').click();
const ratingRecords = await desktop.evaluate(() => JSON.parse(localStorage.getItem("ruankao-answered") || "{}"));
assert.ok(Object.values(ratingRecords).some(record => record.rating === "good"));

await desktop.locator("#themeButton").click();
assert.equal(await desktop.locator("html").getAttribute("data-theme"), "light");
await desktop.locator("#themeButton").click();
assert.equal(await desktop.locator("html").getAttribute("data-theme"), null);

await desktop.locator("#yearFilter").selectOption("2021");
assert.equal(await desktop.locator(".option").count(), 4);
assert.equal(await desktop.locator(".badge.memory").count(), 0);
await desktop.screenshot({ path: path.join(outputDir, "question-bank-desktop.png"), fullPage: true });

const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
mobile.on("pageerror", error => errors.push(error.message));
await mobile.goto(pathToFileURL(htmlPath).href, { waitUntil: "load" });
assert.equal(await mobile.locator(".option").count(), 4);
const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(overflow <= 1, `mobile horizontal overflow: ${overflow}px`);
await mobile.screenshot({ path: path.join(outputDir, "question-bank-mobile.png"), fullPage: true });

await browser.close();
assert.deepEqual(errors, []);
console.log(JSON.stringify({
  desktopScreenshot: path.join(outputDir, "question-bank-desktop.png"),
  mobileScreenshot: path.join(outputDir, "question-bank-mobile.png"),
  mobileHorizontalOverflow: overflow,
  pageErrors: errors
}, null, 2));
