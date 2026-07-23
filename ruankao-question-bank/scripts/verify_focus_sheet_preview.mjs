#!/usr/bin/env node

import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);
const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(scriptDir, "..");
const outputDir = path.join(projectRoot, "output", "anki", "focus-sheet-sample");
const manifestPath = path.join(outputDir, "build-manifest.json");
const reportPath = path.join(outputDir, "visual-verification.json");

const runtimeModules = path.join(
  os.homedir(), ".cache", "codex-runtimes", "codex-primary-runtime",
  "dependencies", "node", "node_modules",
);
const playwrightCandidates = [
  path.join(runtimeModules, "playwright"),
  path.join(
    runtimeModules, ".pnpm", "playwright@1.61.1",
    "node_modules", "playwright",
  ),
];
const playwrightPath = playwrightCandidates.find(candidate => {
  try {
    require.resolve(candidate);
    require.resolve("playwright-core", {
      paths: [path.join(candidate, "node_modules"), path.dirname(candidate)],
    });
    return true;
  } catch {
    return false;
  }
});
assert.ok(playwrightPath, "bundled Playwright runtime not found");
const { chromium } = require(playwrightPath);

const chromeCandidates = [
  process.env.CHROME_PATH,
  path.join(process.env.PROGRAMFILES || "C:\\Program Files", "Google", "Chrome", "Application", "chrome.exe"),
  path.join(process.env["PROGRAMFILES(X86)"] || "C:\\Program Files (x86)", "Google", "Chrome", "Application", "chrome.exe"),
  path.join(process.env.LOCALAPPDATA || "", "Google", "Chrome", "Application", "chrome.exe"),
].filter(Boolean);
const chromePath = chromeCandidates.find(candidate => fs.existsSync(candidate));
assert.ok(chromePath, "local Google Chrome executable not found");

function readPreviewPath() {
  assert.ok(fs.existsSync(manifestPath), `build manifest not found: ${manifestPath}`);
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  assert.equal(typeof manifest.preview, "string", "build manifest preview is missing");
  assert.ok(fs.existsSync(manifest.preview), `preview not found: ${manifest.preview}`);
  return path.resolve(manifest.preview);
}

async function inspectPage(page, previewUrl, viewport) {
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.setViewportSize(viewport);
  await page.goto(previewUrl, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);

  const optionCount = await page.locator(".fs-option").count();
  assert.equal(optionCount, 4, "front must contain exactly four .fs-option elements");
  for (const selector of [
    ".fs-existing-analysis",
    ".fs-codex-analysis",
    ".fs-english-notes",
  ]) {
    assert.equal(await page.locator(selector).count(), 1, `back is missing ${selector}`);
  }

  const horizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  assert.ok(horizontalOverflow <= 1, `horizontal overflow is ${horizontalOverflow}px`);

  return { horizontalOverflow, optionCount, pageErrors };
}

async function captureFace(browser, previewUrl, name, viewport, face, nightMode = false) {
  const page = await browser.newPage({ viewport });
  try {
    const inspection = await inspectPage(page, previewUrl, viewport);
    const frontCard = page.locator(".fs-card").first();
    const backCard = page.locator(".fs-card").nth(1);
    const card = face === "front" ? frontCard : backCard;
    await card.waitFor({ state: "visible" });
    if (face === "back") {
      await page.locator(".fs-wave-image").waitFor({ state: "visible" });
    }

    const lightCardBackground = await frontCard.evaluate(
      element => getComputedStyle(element).backgroundColor,
    );
    let nightCardBackground = null;
    if (nightMode) {
      await page.evaluate(() => document.body.classList.add("nightMode"));
      nightCardBackground = await frontCard.evaluate(
        element => getComputedStyle(element).backgroundColor,
      );
      assert.notEqual(
        nightCardBackground,
        lightCardBackground,
        "night-mode card background must differ from light mode",
      );
    }

    const screenshotPath = path.join(outputDir, `preview-${name}.png`);
    await card.screenshot({
      path: screenshotPath,
      animations: "disabled",
      caret: "hide",
      scale: "css",
    });
    return {
      viewport,
      face,
      horizontalOverflow: inspection.horizontalOverflow,
      optionCount: inspection.optionCount,
      pageErrors: inspection.pageErrors,
      lightCardBackground,
      nightCardBackground,
      screenshot: screenshotPath,
    };
  } finally {
    await page.close();
  }
}

async function main() {
  const previewPath = readPreviewPath();
  const previewUrl = pathToFileURL(previewPath).href;
  const browser = await chromium.launch({
    executablePath: chromePath,
    headless: true,
    args: ["--disable-gpu", "--force-color-profile=srgb"],
  });

  try {
    const checks = {
      desktopFront: await captureFace(browser, previewUrl, "desktop-front", { width: 1440, height: 1100 }, "front"),
      mobileFront: await captureFace(browser, previewUrl, "mobile-front", { width: 390, height: 844 }, "front"),
      mobileBack: await captureFace(browser, previewUrl, "mobile-back", { width: 390, height: 844 }, "back"),
      mobileNight: await captureFace(browser, previewUrl, "mobile-night", { width: 430, height: 932 }, "back", true),
    };
    const pageErrors = Object.values(checks).flatMap(check => check.pageErrors);
    assert.equal(pageErrors.length, 0, `page errors: ${pageErrors.join("; ")}`);
    const report = {
      preview: previewPath,
      chromeExecutable: chromePath,
      playwrightPath,
      checks,
      pageErrors,
    };
    fs.writeFileSync(reportPath, `${JSON.stringify(report, null, 2)}\n`, "utf8");
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
