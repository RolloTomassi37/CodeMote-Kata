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
const diagramPath = path.join(outputDir, "_codemote_manchester.svg");
const expectedDisplayTopic = "计算机网络 / 线路编码与自同步";
const answerText = "曼彻斯特编码";
const conventionLabel = "示例约定：1 = 低→高；0 = 高→低";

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

  const cards = page.locator(".fs-card");
  assert.equal(await cards.count(), 2, "preview must contain front and back cards");
  const frontCard = cards.first();
  const backCard = cards.nth(1);

  const optionCount = await page.locator(".fs-option").count();
  assert.equal(optionCount, 4, "front must contain exactly four .fs-option elements");
  for (const selector of [
    ".fs-existing-analysis",
    ".fs-codex-analysis",
    ".fs-english-notes",
  ]) {
    assert.equal(await page.locator(selector).count(), 1, `back is missing ${selector}`);
  }

  const topBars = page.locator(".fs-topbar");
  assert.equal(await topBars.count(), 2, "front and back must each have a top bar");
  for (let index = 0; index < 2; index += 1) {
    const topBar = topBars.nth(index);
    assert.equal(
      (await topBar.locator(".fs-brand-mark").innerText()).trim(),
      "C",
      `top bar ${index + 1} is missing the C logo`,
    );
    assert.equal(
      (await topBar.locator(".fs-brand").innerText()).replace(/\s+/g, " ").trim(),
      "C CODEMOTE-KATA",
      `top bar ${index + 1} is missing the brand`,
    );
    assert.equal(
      (await topBar.locator(".fs-counter").innerText()).trim(),
      "1 / 1",
      `top bar ${index + 1} is missing CardIndex / CardTotal`,
    );
  }

  const questionType = (await frontCard.locator(".fs-question-type").innerText()).trim();
  assert.equal(questionType, "SINGLE CHOICE · 单项选择");
  const safeFrontMetadata = (
    await frontCard.locator(".fs-header, .fs-footer").allInnerTexts()
  ).join(" ");
  assert.ok(
    safeFrontMetadata.includes(expectedDisplayTopic),
    "front footer is missing the non-revealing display topic",
  );
  assert.ok(
    !safeFrontMetadata.includes(answerText),
    "front metadata/footer leaks the answer text",
  );
  const verifiedBadgeCount = await page.locator(".fs-verified").count();
  assert.equal(verifiedBadgeCount, 1, "preview must show exactly one verified badge");

  const answerLetter = (await backCard.locator(".fs-answer-letter").innerText()).trim();
  const renderedAnswerText = (
    await backCard.locator(".fs-answer-text").innerText()
  ).trim();
  const answerMnemonic = (
    await backCard.locator(".fs-answer-mnemonic").innerText()
  ).trim();
  assert.equal(answerLetter, "C", "back answer letter is incorrect");
  assert.equal(renderedAnswerText, answerText, "back answer text is incorrect");
  assert.ok(answerMnemonic.length > 0, "back answer mnemonic is missing");

  const image = backCard.locator(".fs-wave-image");
  await image.waitFor({ state: "visible" });
  const imageLoad = await image.evaluate(element => ({
    complete: element.complete,
    naturalWidth: element.naturalWidth,
    naturalHeight: element.naturalHeight,
  }));
  assert.equal(imageLoad.complete, true, "diagram image did not finish loading");
  assert.ok(imageLoad.naturalWidth > 0, "diagram image has no intrinsic width");
  assert.ok(imageLoad.naturalHeight > 0, "diagram image has no intrinsic height");

  const horizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  assert.ok(horizontalOverflow <= 1, `horizontal overflow is ${horizontalOverflow}px`);

  return {
    horizontalOverflow,
    optionCount,
    pageErrors,
    topBarCount: await topBars.count(),
    questionType,
    safeFrontMetadata,
    verifiedBadgeCount,
    answerLetter,
    answerText: renderedAnswerText,
    answerMnemonic,
    conventionLabel,
    imageLoad,
  };
}

async function captureFace(browser, previewUrl, name, viewport, face, nightMode = false) {
  const page = await browser.newPage({ viewport });
  try {
    const inspection = await inspectPage(page, previewUrl, viewport);
    const frontCard = page.locator(".fs-card").first();
    const backCard = page.locator(".fs-card").nth(1);
    const card = face === "front" ? frontCard : backCard;
    await card.waitFor({ state: "visible" });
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
      topBarCount: inspection.topBarCount,
      questionType: inspection.questionType,
      safeFrontMetadata: inspection.safeFrontMetadata,
      verifiedBadgeCount: inspection.verifiedBadgeCount,
      answerLetter: inspection.answerLetter,
      answerText: inspection.answerText,
      answerMnemonic: inspection.answerMnemonic,
      conventionLabel: inspection.conventionLabel,
      imageLoad: inspection.imageLoad,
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
  assert.ok(fs.existsSync(diagramPath), `built diagram not found: ${diagramPath}`);
  const diagram = fs.readFileSync(diagramPath, "utf8");
  assert.ok(diagram.includes(conventionLabel), "diagram is missing the convention label");
  assert.ok(diagram.includes("固定中点跳变"), "diagram is missing the midpoint label");
  assert.ok(!/<script\b/i.test(diagram), "diagram must not contain scripts");
  assert.ok(!/\b(?:href|src)\s*=\s*["']https?:/i.test(diagram), "diagram must not load remote assets");
  const previewUrl = pathToFileURL(previewPath).href;
  const browser = await chromium.launch({
    executablePath: chromePath,
    headless: true,
    args: ["--disable-gpu", "--force-color-profile=srgb"],
  });

  try {
    const checks = {
      desktopFront: await captureFace(browser, previewUrl, "desktop-front", { width: 1280, height: 900 }, "front"),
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
