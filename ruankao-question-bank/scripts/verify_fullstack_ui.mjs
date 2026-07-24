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
const readOnly = process.env.READ_ONLY !== "0";
fs.mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch({ headless: true, executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe" });
const errors = [];
const failedRequests = [];

const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
desktop.on("pageerror", (error) => errors.push(error.message));
desktop.on("requestfailed", (request) => failedRequests.push(`${request.method()} ${request.url()}`));
await desktop.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
assert.equal(await desktop.title(), "Codemote-kata");
assert.equal(await desktop.locator('.brand-mark img[src="/codemote-kata-logo.png"]').count(), 1);
assert.equal(await desktop.getByText("Codemote-kata", { exact: true }).count(), 1);
assert.equal(await desktop.getByRole("button", { name: "登录" }).count(), 1);
await desktop.getByRole("button", { name: "登录" }).click();
await desktop.getByRole("dialog", { name: "登录学习账号" }).waitFor();
assert.equal(await desktop.getByLabel("用户名").count(), 1);
assert.equal(await desktop.getByLabel("密码").count(), 1);
assert.equal(await desktop.getByRole("tab", { name: "注册" }).count(), 1);
await desktop.waitForTimeout(250);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-auth-dialog.png"), fullPage: false });
await desktop.getByRole("button", { name: "关闭账号窗口" }).click();
assert.equal(await desktop.getByRole("dialog").count(), 0);
const brandLogoMetrics = await desktop.locator(".brand-mark").evaluate((mark) => {
  const image = mark.querySelector("img");
  const markBox = mark.getBoundingClientRect();
  const imageBox = image.getBoundingClientRect();
  return {
    naturalWidth: image.naturalWidth,
    naturalHeight: image.naturalHeight,
    renderedScaleX: imageBox.width / markBox.width,
    renderedScaleY: imageBox.height / markBox.height,
    centerOffsetX: imageBox.x + imageBox.width / 2 - (markBox.x + markBox.width / 2),
    centerOffsetY: imageBox.y + imageBox.height / 2 - (markBox.y + markBox.height / 2),
  };
});
assert.deepEqual(
  { width: brandLogoMetrics.naturalWidth, height: brandLogoMetrics.naturalHeight },
  { width: 512, height: 512 }
);
assert.ok(
  brandLogoMetrics.renderedScaleX >= 2.4 && brandLogoMetrics.renderedScaleX <= 2.6,
  `brand logo horizontal scale should crop source padding cleanly, got ${brandLogoMetrics.renderedScaleX}`
);
assert.ok(
  brandLogoMetrics.renderedScaleY >= 2.4 && brandLogoMetrics.renderedScaleY <= 2.6,
  `brand logo vertical scale should preserve its aspect ratio, got ${brandLogoMetrics.renderedScaleY}`
);
assert.ok(Math.abs(brandLogoMetrics.centerOffsetX) <= 0.5, `brand logo should be horizontally centered, got ${brandLogoMetrics.centerOffsetX}px`);
assert.ok(
  brandLogoMetrics.centerOffsetY >= 0.5 && brandLogoMetrics.centerOffsetY <= 1.5,
  `brand logo should be centered with a 1px optical offset, got ${brandLogoMetrics.centerOffsetY}px`
);
assert.equal(await desktop.locator(".subject-tab").count(), 3);
assert.equal(await desktop.getByRole("tab", { name: "综合知识" }).count(), 1);
assert.equal(await desktop.getByRole("tab", { name: "案例分析" }).count(), 1);
assert.equal(await desktop.getByRole("tab", { name: "论文" }).count(), 1);
await desktop.locator(".option").first().waitFor();
assert.equal(await desktop.locator(".option").count(), 4);
assert.equal(await desktop.locator(".workspace-sidebar").count(), 1);
assert.equal(await desktop.locator(".right-column").count(), 1);
const yearOptions = desktop.locator(".compact-field select").first().locator("option");
assert.ok((await yearOptions.allTextContents()).includes("2010"), "2010 should be available after publishing the history corpus");
assert.ok((await yearOptions.allTextContents()).includes("2016"), "2016 should be available after publishing the history corpus");
const pending2024 = yearOptions.filter({ hasText: "2024（资料待恢复）" });
assert.equal(await pending2024.count(), 1);
assert.equal(await pending2024.evaluate((option) => option.disabled), true);
assert.match(await desktop.locator(".session-progress strong").innerText(), /^1 \/ 1003$/);
await desktop.locator(".compact-field select").first().selectOption("2010");
await desktop.getByText("1 / 70", { exact: true }).first().waitFor();
assert.equal(await desktop.locator(".chip.warning").getByText("待校验").count(), 1);
await desktop.locator(".compact-field select").first().selectOption("");
await desktop.getByText("1 / 1003", { exact: true }).first().waitFor();
await desktop.screenshot({ path: path.join(outputDir, "fullstack-desktop.png"), fullPage: true });

await desktop.route("**/api/v1/questions/*/ai-explanation", async (route) => {
  await route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({
      questionId: "fixture-question",
      provider: "deepseek",
      model: "deepseek-v4-flash",
      promptVersion: 1,
      content: "【考点定位】\n本题考查曼彻斯特编码的自同步特征。\n\n【易错点】\n码元中点必然发生跳变。",
      cached: false,
      generatedAt: new Date().toISOString(),
    }),
  });
});

if (readOnly) {
  await desktop.route("**/api/v1/questions/*/attempts", async (route) => {
    const questionId = decodeURIComponent(route.request().url().split("/questions/")[1].split("/attempts")[0]);
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        id: 900001,
        questionId,
        selected: "A",
        correct: false,
        answer: "C",
        analysis: "曼彻斯特编码在每个码元中间产生一次电平跳变，因此能够从数据信号中提取同步时钟。",
        knowledgeZh: "曼彻斯特编码把时钟与数据合并在同一信号中，码元中点必然跳变，便于接收端同步，但占用带宽较高。",
        knowledgeEn: "Manchester encoding combines clock and data in one signal. A mandatory mid-bit transition supports synchronization, at the cost of higher bandwidth.",
        source: "UI verification fixture",
        answeredAt: new Date().toISOString(),
      }),
    });
  });
}

await desktop.locator(".option").first().click();
await desktop.getByRole("button", { name: "提交答案" }).click();
await desktop.locator(".answer-panel").waitFor();
assert.equal(await desktop.locator(".analysis-section.knowledge-zh").count(), 1);
assert.equal(await desktop.locator(".analysis-section.knowledge-en").count(), 1);
assert.ok((await desktop.locator(".knowledge-zh p").innerText()).length > 20);
assert.ok((await desktop.locator(".knowledge-en p").innerText()).length > 20);
assert.equal(await desktop.locator(".knowledge-en").getAttribute("lang"), "en");
await desktop.getByRole("button", { name: "AI 深度解析" }).click();
await desktop.locator(".ai-explanation-panel").waitFor();
assert.match(await desktop.locator(".ai-explanation-content").innerText(), /曼彻斯特编码/);
assert.equal(await desktop.getByRole("button", { name: "重新生成 AI 解析" }).count(), 1);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-bilingual-answer.png"), fullPage: true });
assert.equal(await desktop.locator(".rating-button").count(), 4);

if (!readOnly) {
  await desktop.getByRole("button", { name: /良好/ }).click();
  await desktop.getByText("2 / 1003", { exact: true }).first().waitFor();
  await desktop.getByRole("button", { name: "收藏本题" }).click();
}

if (readOnly) {
  await desktop.route("**/api/v1/subjective-items/*/draft", async (route) => {
    const itemId = decodeURIComponent(route.request().url().split("/subjective-items/")[1].split("/draft")[0]);
    if (route.request().method() === "GET") {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ draft: null }) });
      return;
    }
    const input = route.request().postDataJSON();
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ itemId, answer: input.answer, elapsedSeconds: input.elapsedSeconds, updatedAt: new Date().toISOString() }),
    });
  });
  await desktop.route("**/api/v1/subjective-items/*/attempts", async (route) => {
    const itemId = decodeURIComponent(route.request().url().split("/subjective-items/")[1].split("/attempts")[0]);
    if (route.request().method() === "GET") {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ items: [], total: 0 }) });
      return;
    }
    const input = route.request().postDataJSON();
    const responses = Object.fromEntries(Object.keys(input.answer.responses ?? {}).map((key) => [key, `这是 ${key.toUpperCase()} 的参考答案，用于验证提交后的逐问对照界面。`]));
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({
        id: 910001, itemId, answer: input.answer, referenceAnswer: { kind: "case", responses },
        scoringPoints: Object.entries(responses).map(([requirementId, text]) => ({ requirementId, text })),
        elapsedSeconds: input.elapsedSeconds, submittedAt: new Date().toISOString(),
      }),
    });
  });
  await desktop.route("**/api/v1/subjective-attempts/*/rating", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(route.request().postDataJSON()) });
  });
}

await desktop.getByRole("tab", { name: "案例分析" }).click();
await desktop.locator(".subjective-card").waitFor();
assert.ok((await desktop.locator(".case-answer-block textarea").count()) >= 2);
for (const textarea of await desktop.locator(".case-answer-block textarea").all()) {
  await textarea.fill("先明确质量属性和约束，再给出可落地的架构策略、取舍与验证方法。");
}
await desktop.getByText("已保存到服务器", { exact: true }).waitFor({ timeout: 5000 });
await desktop.getByRole("button", { name: "提交作答" }).click();
await desktop.locator(".subjective-review").waitFor();
assert.equal(await desktop.locator(".reference-block").count(), await desktop.locator(".case-answer-block").count());
assert.equal(await desktop.locator(".subjective-rating .rating-button").count(), 4);
await desktop.locator(".subjective-rating .rating-button").filter({ hasText: "良好" }).click();
await desktop.locator(".history-entry").waitFor();
await desktop.screenshot({ path: path.join(outputDir, "fullstack-subjective-case.png"), fullPage: true });

await desktop.getByRole("tab", { name: "论文" }).click();
await desktop.locator(".essay-editor").waitFor();
assert.equal(await desktop.getByLabel("论文摘要").count(), 1);
assert.equal(await desktop.getByLabel("论文正文").count(), 1);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-subjective-essay.png"), fullPage: true });

await desktop.getByRole("button", { name: "版本记录" }).click();
await desktop.getByRole("heading", { name: "版本记录" }).waitFor();
await desktop.locator(".version-entry").first().waitFor();
assert.equal(await desktop.locator(".version-entry").count(), 14);
assert.equal(await desktop.locator(".version-entry").first().getByText("v0.14.0").count(), 1);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-versions.png"), fullPage: true });

const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
mobile.on("pageerror", (error) => errors.push(error.message));
mobile.on("requestfailed", (request) => failedRequests.push(`${request.method()} ${request.url()}`));
await mobile.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
await mobile.locator(".option").first().waitFor();
assert.equal(await mobile.locator(".option").count(), 4);
assert.equal(await mobile.getByRole("button", { name: "登录" }).count(), 1);
await mobile.getByRole("button", { name: "登录" }).click();
await mobile.getByRole("dialog", { name: "登录学习账号" }).waitFor();
const authDialogBox = await mobile.locator(".auth-dialog").boundingBox();
assert.ok(authDialogBox && authDialogBox.x >= 0 && authDialogBox.x + authDialogBox.width <= 390, "mobile auth dialog overflows the viewport");
await mobile.getByRole("button", { name: "关闭账号窗口" }).click();
const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(overflow <= 1, `mobile horizontal overflow: ${overflow}px`);
const actionBox = await mobile.locator(".question-actions").boundingBox();
assert.ok(actionBox && actionBox.x >= 0 && actionBox.x + actionBox.width <= 390, "mobile action bar overflows the viewport");
await mobile.screenshot({ path: path.join(outputDir, "fullstack-mobile.png"), fullPage: true });
await mobile.getByRole("tab", { name: "案例分析" }).click();
await mobile.locator(".subjective-card").waitFor();
const subjectiveOverflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(subjectiveOverflow <= 1, `mobile subjective horizontal overflow: ${subjectiveOverflow}px`);
await mobile.screenshot({ path: path.join(outputDir, "fullstack-subjective-mobile.png"), fullPage: true });

const dark = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
dark.on("pageerror", (error) => errors.push(error.message));
dark.on("requestfailed", (request) => failedRequests.push(`${request.method()} ${request.url()}`));
await dark.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
await dark.getByRole("button", { name: "切换明暗主题" }).click();
assert.equal(await dark.locator("html").getAttribute("data-theme"), "dark");
await dark.waitForTimeout(250);
await dark.screenshot({ path: path.join(outputDir, "fullstack-dark.png"), fullPage: true });

await browser.close();
assert.deepEqual(errors, []);
assert.deepEqual(failedRequests, []);
console.log(JSON.stringify({
  desktop: path.join(outputDir, "fullstack-desktop.png"),
  authDialog: path.join(outputDir, "fullstack-auth-dialog.png"),
  bilingualAnswer: path.join(outputDir, "fullstack-bilingual-answer.png"),
  subjectiveCase: path.join(outputDir, "fullstack-subjective-case.png"),
  subjectiveEssay: path.join(outputDir, "fullstack-subjective-essay.png"),
  subjectiveMobile: path.join(outputDir, "fullstack-subjective-mobile.png"),
  mobile: path.join(outputDir, "fullstack-mobile.png"),
  dark: path.join(outputDir, "fullstack-dark.png"),
  versions: path.join(outputDir, "fullstack-versions.png"),
  mobileHorizontalOverflow: overflow,
  mobileSubjectiveHorizontalOverflow: subjectiveOverflow,
  pageErrors: errors,
  failedRequests,
}, null, 2));
