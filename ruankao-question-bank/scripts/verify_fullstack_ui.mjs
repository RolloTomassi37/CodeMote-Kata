import assert from "node:assert/strict";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require(
  "C:/Users/极客/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright"
);
const fs = require("node:fs");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outputDir = path.join(root, "output");
const readOnly = process.env.READ_ONLY !== "0";
fs.mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch({ headless: true, executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe" });
const errors = [];
const failedRequests = [];
const fixtureUser = { id: 900001, username: "playwright.learner", createdAt: new Date().toISOString() };
const corpusItems = JSON.parse(fs.readFileSync(path.join(root, "backend", "seed", "questions.json"), "utf8"))
  .map(({ answer, analysis, knowledgeZh, knowledgeEn, source, ...question }) => ({ ...question, favorite: false }));
const subjectiveItems = JSON.parse(fs.readFileSync(path.join(root, "backend", "seed", "subjective-items.json"), "utf8"))
  .filter((item) => item.status === "已发布")
  .map(({ referenceAnswer, scoringPoints, ...item }) => item);
assert.ok(corpusItems.length >= 50, "UI verification requires at least 50 objective questions");
const fixtureQuestions = Array.from({ length: 50 }, (_, index) => corpusItems[(index * 17) % 50]);
const fixtureYears = [...new Set(corpusItems.map((question) => question.year))].sort((a, b) => b - a);
const fixtureTopics = [...new Set(corpusItems.map((question) => question.topic).filter(Boolean))]
  .slice(0, 20)
  .map((name) => ({ name, count: corpusItems.filter((question) => question.topic === name).length }));
const fixtureVersions = Array.from({ length: 18 }, (_, index) => ({
  version: index === 0 ? "0.16.0" : `0.${15 - Math.floor((index - 1) / 2)}.${(index - 1) % 2}`,
  title: index === 0 ? "智能随机组卷" : `版本记录 ${18 - index}`,
  description: "用于验证受保护工作区内的版本记录页面。",
  changes: ["账号会话与学习数据按用户隔离"],
  releasedAt: new Date(2026, 6, 24 - index).toISOString(),
}));
let fixtureSessionID = 900001;
let fixtureCurrentIndex = 0;
let fixtureSessionAttempts = new Map();

function currentFixtureSession() {
  return {
    id: fixtureSessionID,
    criteria: { mode: "default", profile: "balanced", recallOnly: false, favoriteOnly: false },
    randomSeed: 202607240016,
    questionCount: 50,
    fallbackCount: 0,
    currentIndex: fixtureCurrentIndex,
    items: fixtureQuestions.map((question, position) => ({
      position,
      question,
      seenBefore: position < 3 || fixtureSessionAttempts.has(question.id),
      attemptCount: position < 3 ? position + 1 : Number(fixtureSessionAttempts.has(question.id)),
      sessionAttempt: fixtureSessionAttempts.get(question.id),
    })),
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
}

function recordFailedRequest(request) {
  const errorText = request.failure()?.errorText ?? "";
  if (errorText.includes("ERR_ABORTED")) return;
  failedRequests.push(`${request.method()} ${request.url()} (${errorText})`);
}

async function mockCurrentUser(page) {
  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ user: fixtureUser }) });
  });
  await page.route("**/api/v1/auth/login", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ user: fixtureUser }) });
  });
}

async function mockPractice(page) {
  await page.route("**/api/v1/catalog", async (route) => {
    const entries = ["综合知识", "案例分析", "论文"].map((subject) => {
      const items = subject === "综合知识"
        ? corpusItems
        : subjectiveItems.filter((item) => item.subject === subject);
      return {
        subject,
        kind: subject === "综合知识" ? "objective" : "subjective",
        years: [...new Set(items.map((item) => item.year))].sort((a, b) => b - a),
        publishedCount: items.length,
        draftCount: 0,
      };
    });
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ subjects: entries }) });
  });
  await page.route("**/api/v1/versions", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ items: fixtureVersions, total: fixtureVersions.length }) });
  });
  await page.route(/\/api\/v1\/subjective-items(?:\?.*)?$/, async (route) => {
    const url = new URL(route.request().url());
    const subject = url.searchParams.get("subject");
    const year = Number(url.searchParams.get("year")) || 0;
    const search = (url.searchParams.get("q") ?? "").toLowerCase();
    const items = subjectiveItems.filter((item) =>
      (!subject || item.subject === subject) &&
      (!year || item.year === year) &&
      (!search || `${item.title} ${item.topic} ${item.prompt}`.toLowerCase().includes(search))
    );
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ items, total: items.length }) });
  });
  await page.route("**/api/v1/stats", async (route) => {
    const attempts = [...fixtureSessionAttempts.values()];
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        answered: attempts.length,
        correct: attempts.filter((attempt) => attempt.correct).length,
        accuracy: attempts.length ? attempts.filter((attempt) => attempt.correct).length / attempts.length : 0,
        favorites: 0,
      }),
    });
  });
  await page.route("**/api/v1/practice/meta", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        years: fixtureYears,
        topics: fixtureTopics,
        profiles: ["balanced", "unseen", "review", "random"],
        questionCount: 50,
      }),
    });
  });
  await page.route(/\/api\/v1\/practice-sessions(?:\/active|\/\d+)?(?:\?.*)?$/, async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/active")) {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ session: currentFixtureSession() }) });
      return;
    }
    if (route.request().method() === "PATCH") {
      fixtureCurrentIndex = route.request().postDataJSON().currentIndex;
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ currentIndex: fixtureCurrentIndex }) });
      return;
    }
    fixtureSessionID += 1;
    fixtureCurrentIndex = 0;
    fixtureSessionAttempts = new Map();
    fixtureQuestions.push(fixtureQuestions.shift());
    await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(currentFixtureSession()) });
  });
}

const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
desktop.on("pageerror", (error) => errors.push(error.message));
desktop.on("requestfailed", recordFailedRequest);
await desktop.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
assert.equal(await desktop.title(), "Codemote-kata");
await desktop.locator(".auth-page").waitFor();
assert.equal(await desktop.locator('.auth-mark img[src="/codemote-kata-logo.png"]').count(), 1);
assert.equal(await desktop.getByText("Codemote-kata", { exact: true }).count(), 1);
assert.equal(await desktop.getByRole("heading", { name: "登录学习账号" }).count(), 1);
assert.equal(await desktop.getByLabel("用户名").count(), 1);
assert.equal(await desktop.getByLabel("密码", { exact: true }).count(), 1);
assert.equal(await desktop.getByRole("tab", { name: "注册" }).count(), 1);
assert.equal(await desktop.locator(".workspace-shell").count(), 0);
assert.equal(await desktop.locator(".question-card").count(), 0);
await desktop.getByRole("tab", { name: "注册" }).click();
assert.equal(await desktop.getByLabel("确认密码").count(), 1);
await desktop.getByRole("tab", { name: "登录" }).click();
await desktop.locator(".auth-privacy summary").click();
assert.match(await desktop.locator(".auth-privacy p").innerText(), /HttpOnly Cookie/);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-auth-page.png"), fullPage: true });
const brandLogoMetrics = await desktop.locator(".auth-mark").first().evaluate((mark) => {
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

await mockCurrentUser(desktop);
await mockPractice(desktop);
await desktop.getByLabel("用户名").fill("playwright.learner");
await desktop.getByLabel("密码", { exact: true }).fill("test-password-2026");
await desktop.getByRole("button", { name: "登录并进入工作区" }).click();
await desktop.locator(".option").first().waitFor();
assert.equal(await desktop.locator(".auth-page").count(), 0);
assert.equal(await desktop.locator(".subject-tab").count(), 3);
assert.equal(await desktop.locator(".workspace-sidebar").count(), 1);
assert.ok((await desktop.getByText("playwright.learner", { exact: true }).count()) >= 1);
assert.equal(await desktop.locator(".option").count(), 4);
assert.equal(await desktop.locator(".right-column").count(), 1);
assert.match(await desktop.locator(".session-progress strong").innerText(), /^1 \/ 50$/);
assert.equal(await desktop.locator(".q-dot").count(), 25);
assert.equal(await desktop.locator(".q-dot.seen").count(), 3);
assert.equal(await desktop.getByText("做过 1 次", { exact: true }).count(), 1);
assert.equal(await desktop.getByRole("button", { name: "换一套 50 题" }).count(), 1);
const firstQuestionText = await desktop.locator(".question-title").innerText();
await desktop.getByRole("tab", { name: "按年份" }).click();
await desktop.getByLabel("组卷年份").selectOption(String(fixtureYears.at(-1)));
assert.equal(await desktop.locator(".question-title").innerText(), firstQuestionText, "editing conditions must not replace the current paper");
await desktop.getByRole("tab", { name: "默认规则" }).click();
await desktop.getByRole("button", { name: "第 7 题" }).click();
await desktop.getByText("7 / 50", { exact: true }).first().waitFor();
const seventhQuestionText = await desktop.locator(".question-title").innerText();
await desktop.getByRole("button", { name: "切换明暗主题" }).click();
assert.equal(await desktop.locator(".question-title").innerText(), seventhQuestionText, "theme changes must preserve the current question");
await desktop.getByRole("button", { name: "版本记录" }).click();
await desktop.getByRole("heading", { name: "版本记录", exact: true }).waitFor();
await desktop.getByRole("button", { name: "智能刷题" }).click();
await desktop.getByText("7 / 50", { exact: true }).first().waitFor();
assert.equal(await desktop.locator(".question-title").innerText(), seventhQuestionText, "page navigation must restore the current question");
await desktop.reload({ waitUntil: "networkidle" });
await desktop.getByText("7 / 50", { exact: true }).first().waitFor();
assert.equal(await desktop.locator(".question-title").innerText(), seventhQuestionText, "reload must restore the current paper and position");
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
    const selected = route.request().postDataJSON().selected;
    const correct = selected === "D";
    const attempt = {
      id: 900001 + fixtureSessionAttempts.size,
      questionId,
      selected,
      correct,
      answer: correct ? selected : selected === "C" ? "B" : "C",
      analysis: "曼彻斯特编码在每个码元中间产生一次电平跳变，因此能够从数据信号中提取同步时钟。",
      knowledgeZh: "曼彻斯特编码把时钟与数据合并在同一信号中，码元中点必然跳变，便于接收端同步，但占用带宽较高。",
      knowledgeEn: "Manchester encoding combines clock and data in one signal. A mandatory mid-bit transition supports synchronization, at the cost of higher bandwidth.",
      source: "UI verification fixture",
      answeredAt: new Date().toISOString(),
    };
    fixtureSessionAttempts.set(questionId, attempt);
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify(attempt),
    });
  });
}

await desktop.locator(".option").first().click();
assert.equal(await desktop.locator(".option.selected").count(), 1);
await desktop.getByRole("button", { name: "版本记录" }).click();
await desktop.getByRole("heading", { name: "版本记录", exact: true }).waitFor();
await desktop.getByRole("button", { name: "智能刷题" }).click();
await desktop.locator(".option").first().waitFor();
assert.equal(await desktop.locator(".option.selected").count(), 1, "unsubmitted selection should survive page navigation");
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
await desktop.getByRole("button", { name: "版本记录" }).click();
await desktop.getByRole("heading", { name: "版本记录", exact: true }).waitFor();
await desktop.getByRole("button", { name: "智能刷题" }).click();
await desktop.locator(".answer-panel").waitFor();
assert.equal(await desktop.getByText("7 / 50", { exact: true }).count(), 1);
assert.equal(await desktop.locator(".q-dot.answered").count(), 1, "submitted result should be restored with the paper");
assert.equal(await desktop.locator(".q-dot.wrong").count(), 1, "wrong answer should use the red answer-card state");
assert.equal(await desktop.getByText("答错", { exact: true }).count(), 1);
await desktop.locator(".q-dot").nth(7).click();
await desktop.locator(".option").filter({ hasText: /^D/ }).click();
await desktop.getByRole("button", { name: "提交答案" }).click();
await desktop.locator(".answer-panel.correct-result").waitFor();
assert.equal(await desktop.locator(".q-dot.correct").count(), 1, "correct answer should use the green answer-card state");
assert.equal(await desktop.locator(".q-dot.current.correct").count(), 1, "current correct answer should remain green");
await desktop.locator(".q-dot").nth(6).click();

if (!readOnly) {
  await desktop.getByRole("button", { name: /良好/ }).click();
  await desktop.getByText("8 / 50", { exact: true }).first().waitFor();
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
await desktop.getByRole("heading", { name: "版本记录", exact: true }).waitFor();
await desktop.locator(".version-entry").first().waitFor();
assert.equal(await desktop.locator(".version-entry").count(), 18);
assert.equal(await desktop.locator(".version-entry").first().getByText("v0.16.0").count(), 1);
await desktop.screenshot({ path: path.join(outputDir, "fullstack-versions.png"), fullPage: true });
await desktop.getByRole("button", { name: "账号 playwright.learner" }).click();
await desktop.getByRole("button", { name: "退出登录" }).click();
await desktop.locator(".auth-page").waitFor();
assert.equal(await desktop.locator(".workspace-shell").count(), 0, "logout must remove the protected workspace");

const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
mobile.on("pageerror", (error) => errors.push(error.message));
mobile.on("requestfailed", recordFailedRequest);
await mobile.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
await mobile.locator(".auth-page").waitFor();
assert.equal(await mobile.getByRole("heading", { name: "登录学习账号" }).count(), 1);
assert.equal(await mobile.locator(".workspace-shell").count(), 0);
const authPanelBox = await mobile.locator(".auth-panel").boundingBox();
assert.ok(authPanelBox && authPanelBox.x >= 0 && authPanelBox.x + authPanelBox.width <= 390, "mobile auth panel overflows the viewport");
const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(overflow <= 1, `mobile horizontal overflow: ${overflow}px`);
await mobile.screenshot({ path: path.join(outputDir, "fullstack-auth-mobile.png"), fullPage: true });
await mockCurrentUser(mobile);
await mockPractice(mobile);
await mobile.route("**/api/v1/subjective-items/*/draft", async (route) => {
  await route.fulfill({ contentType: "application/json", body: JSON.stringify({ draft: null }) });
});
await mobile.route("**/api/v1/subjective-items/*/attempts", async (route) => {
  await route.fulfill({ contentType: "application/json", body: JSON.stringify({ items: [], total: 0 }) });
});
await mobile.reload({ waitUntil: "networkidle" });
await mobile.locator(".option").first().waitFor();
assert.equal(await mobile.locator(".option").count(), 4);
assert.equal(await mobile.getByText("7 / 50", { exact: true }).count(), 1);
assert.equal(await mobile.getByRole("button", { name: "换一套 50 题" }).count(), 1);
const practiceOverflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(practiceOverflow <= 1, `mobile practice horizontal overflow: ${practiceOverflow}px`);
const actionBox = await mobile.locator(".question-actions").boundingBox();
assert.ok(actionBox && actionBox.x >= 0 && actionBox.x + actionBox.width <= 390, "mobile action bar overflows the viewport");
await mobile.screenshot({ path: path.join(outputDir, "fullstack-mobile.png"), fullPage: true });
await mobile.getByRole("tab", { name: "案例分析" }).click();
await mobile.locator(".subjective-card").waitFor();
const subjectiveOverflow = await mobile.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
assert.ok(subjectiveOverflow <= 1, `mobile subjective horizontal overflow: ${subjectiveOverflow}px`);
await mobile.screenshot({ path: path.join(outputDir, "fullstack-subjective-mobile.png"), fullPage: true });

const expired = await browser.newPage({ viewport: { width: 1280, height: 860 } });
expired.on("pageerror", (error) => errors.push(error.message));
expired.on("requestfailed", recordFailedRequest);
await mockCurrentUser(expired);
await mockPractice(expired);
await expired.goto("http://127.0.0.1:5173", { waitUntil: "networkidle" });
await expired.locator(".option").first().waitFor();
await expired.route("**/api/v1/versions", async (route) => {
  await route.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ error: "会话已过期" }) });
});
await expired.getByRole("button", { name: "版本记录" }).click();
await expired.locator(".auth-page").waitFor();
assert.equal(await expired.locator(".workspace-shell").count(), 0, "401 response must return to the isolated auth page");

const dark = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
dark.on("pageerror", (error) => errors.push(error.message));
dark.on("requestfailed", recordFailedRequest);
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
  authPage: path.join(outputDir, "fullstack-auth-page.png"),
  authMobile: path.join(outputDir, "fullstack-auth-mobile.png"),
  bilingualAnswer: path.join(outputDir, "fullstack-bilingual-answer.png"),
  subjectiveCase: path.join(outputDir, "fullstack-subjective-case.png"),
  subjectiveEssay: path.join(outputDir, "fullstack-subjective-essay.png"),
  subjectiveMobile: path.join(outputDir, "fullstack-subjective-mobile.png"),
  mobile: path.join(outputDir, "fullstack-mobile.png"),
  dark: path.join(outputDir, "fullstack-dark.png"),
  versions: path.join(outputDir, "fullstack-versions.png"),
  mobileHorizontalOverflow: overflow,
  mobilePracticeHorizontalOverflow: practiceOverflow,
  mobileSubjectiveHorizontalOverflow: subjectiveOverflow,
  pageErrors: errors,
  failedRequests,
}, null, 2));
