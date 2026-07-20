import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const source = fs.readFileSync(path.join(root, "web", "questions-preview.js"), "utf8");
const sandbox = { window: {} };
vm.runInNewContext(source, sandbox, { filename: "questions-preview.js" });
const questions = sandbox.window.RUANKAO_QUESTIONS;

if (!Array.isArray(questions) || questions.length === 0) {
  throw new Error("questions-preview.js did not expose any questions");
}

const targetDir = path.join(root, "backend", "seed");
fs.mkdirSync(targetDir, { recursive: true });
fs.writeFileSync(path.join(targetDir, "questions.json"), JSON.stringify(questions, null, 2) + "\n", "utf8");
console.log(`exported ${questions.length} questions`);
