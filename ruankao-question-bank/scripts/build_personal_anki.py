#!/usr/bin/env python3
"""Build the personalized Ruankao Anki deck from the curated question seed."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_DEPS = PROJECT_ROOT / "output" / "anki" / ".deps"
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))

try:
    import genanki
except ImportError as exc:  # pragma: no cover - runtime dependency guard
    raise SystemExit(
        "Missing genanki. Install it with: python -m pip install genanki"
    ) from exc

DEFAULT_QUESTIONS = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "output"
    / "anki"
    / "系统架构设计师_个人定制真题_V4_OCR复原版.apkg"
)
DEFAULT_APHELIOS = Path(
    "D:/geek_shiguang/文档/文件/2026/7/9/厄斐琉斯_精选完整台词多皮肤封面_103张.apkg"
)
DEFAULT_ZED = Path(
    "D:/geek_shiguang/文档/文件/2026/7/9/影流之主劫_精选完整台词听力_177张.apkg"
)

MODEL_ID = 1707202611
DECK_ID = 1707202612
DECK_NAME = "软考高级::系统架构设计师::个人定制真题 V4"
MODEL_NAME = "系统架构设计师·个人选择题 v4"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


CARD_CSS = r"""
:root {
  --ink: #f7f8fb;
  --muted: #aeb7c4;
  --deep: #090b10;
  --panel: #10141c;
  --panel-strong: #151b25;
  --line: rgba(210, 222, 237, 0.16);
  --cyan: #79ddf2;
  --violet: #b69cff;
  --amber: #f6c86a;
  --green: #6cdda6;
  --red: #ff7890;
}

* { box-sizing: border-box; }

.card {
  margin: 0;
  padding: 16px 10px 28px;
  color: var(--ink);
  background: var(--deep);
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC",
    "Noto Sans SC", "Segoe UI", sans-serif;
  text-align: left;
}

.rq-shell { width: 100%; max-width: 820px; margin: 0 auto; }

.rq-card {
  overflow: hidden;
  border: 1px solid rgba(195, 213, 234, 0.2);
  border-radius: 8px;
  background: var(--panel);
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.48);
}

.rq-hero {
  position: relative;
  min-height: 220px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  isolation: isolate;
  overflow: hidden;
}

.rq-answer .rq-hero { min-height: 176px; }

.rq-hero-image {
  position: absolute;
  inset: 0;
  z-index: -3;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: 52% 28%;
  filter: brightness(0.46) saturate(0.84);
}

.rq-hero-shade {
  position: absolute;
  inset: 0;
  z-index: -2;
  background: rgba(4, 7, 13, 0.36);
  border-bottom: 1px solid rgba(190, 210, 232, 0.16);
}

.rq-topline,
.rq-identity,
.rq-progress-copy,
.rq-answer-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.rq-kicker,
.rq-topic {
  display: inline-flex;
  align-items: center;
  min-width: 0;
  padding: 7px 10px;
  border: 1px solid rgba(215, 226, 240, 0.25);
  border-radius: 999px;
  background: rgba(5, 8, 14, 0.72);
  color: #eef6ff;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0;
}

.rq-topic::before {
  content: "";
  width: 7px;
  height: 7px;
  margin-right: 7px;
  border-radius: 50%;
  background: var(--cyan);
  box-shadow: 0 0 12px rgba(121, 221, 242, 0.78);
}

.rq-identity h1 {
  margin: 0;
  font-size: 36px;
  line-height: 1;
  letter-spacing: 0;
  text-shadow: 0 6px 24px #000;
}

.rq-identity p {
  margin: 9px 0 0;
  color: #e6edf5;
  font-size: 15px;
  font-weight: 650;
  letter-spacing: 0;
}

.rq-count { min-width: 88px; text-align: right; }
.rq-count small { display: block; color: #bac5d2; font-size: 10px; }
.rq-count b { display: block; margin-top: 4px; color: var(--cyan); font-size: 18px; }

.rq-body { padding: 22px; }

.rq-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 13px;
}

.rq-meta span {
  padding: 5px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--muted);
  background: #0c1017;
  font-size: 10px;
}

.rq-meta .rq-recall { color: var(--amber); border-color: rgba(246, 200, 106, 0.38); }
.rq-meta .rq-verified { color: var(--green); border-color: rgba(108, 221, 166, 0.38); }
.rq-meta .rq-pending { color: #ffb177; border-color: rgba(255, 177, 119, 0.36); }

.rq-eyebrow {
  color: var(--cyan);
  font-size: 10px;
  font-weight: 850;
  letter-spacing: 0;
}

.rq-question {
  margin: 8px 0 18px;
  color: var(--ink);
  font-size: 21px;
  line-height: 1.58;
  letter-spacing: 0;
  overflow-wrap: anywhere;
}

.rq-options { display: grid; gap: 9px; }

.rq-option {
  width: 100%;
  min-height: 54px;
  padding: 11px 13px;
  display: grid;
  grid-template-columns: 32px minmax(0, 1fr) 18px;
  align-items: center;
  gap: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  color: #edf2f8;
  background: var(--panel-strong);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.rq-option-key {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(121, 221, 242, 0.34);
  border-radius: 50%;
  color: var(--cyan);
  background: #0c1119;
  font-size: 12px;
  font-weight: 850;
}

.rq-option-text { min-width: 0; font-size: 15px; line-height: 1.5; overflow-wrap: anywhere; }
.rq-option-mark { color: transparent; font-size: 16px; font-weight: 900; }

.rq-option.is-selected { border-color: var(--violet); background: #1b1930; }
.rq-option.is-selected .rq-option-key { color: #fff; border-color: var(--violet); background: #574596; }
.rq-option.is-correct { border-color: var(--green); background: #11251d; }
.rq-option.is-correct .rq-option-key { color: #06140d; border-color: var(--green); background: var(--green); }
.rq-option.is-correct .rq-option-mark { color: var(--green); }
.rq-option.is-wrong { border-color: var(--red); background: #2a141a; }
.rq-option.is-wrong .rq-option-key { color: #fff; border-color: var(--red); background: #9c354a; }
.rq-option.is-wrong .rq-option-mark { color: var(--red); }

.rq-selection {
  min-height: 20px;
  margin-top: 13px;
  color: var(--muted);
  font-size: 11px;
}

.rq-selection strong { color: var(--violet); }

.rq-answer-block {
  margin-top: 19px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
}

.rq-answer-line { align-items: flex-start; }

.rq-answer-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--green);
  font-size: 11px;
  font-weight: 850;
}

.rq-answer-badge b {
  width: 29px;
  height: 29px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  color: #06140d;
  background: var(--green);
  font-size: 15px;
}

.rq-your-answer { color: var(--muted); font-size: 11px; text-align: right; }
.rq-your-answer b { color: var(--violet); }

.rq-analysis {
  margin-top: 16px;
  padding: 15px 0 2px;
  border-top: 1px solid var(--line);
  color: #dce3eb;
  font-size: 14px;
  line-height: 1.72;
  overflow-wrap: anywhere;
}

.rq-analysis small,
.rq-knowledge small,
.rq-source small {
  display: block;
  margin-bottom: 7px;
  color: var(--cyan);
  font-size: 10px;
  font-weight: 850;
}

.rq-knowledge {
  margin-top: 14px;
  padding: 14px 15px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--cyan);
  border-radius: 6px;
  color: #dce3eb;
  background: #0c1017;
  font-size: 13px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}

.rq-knowledge-en { border-left-color: var(--violet); }
.rq-knowledge-en small { color: var(--violet); }

.rq-source {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 11px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.rq-footer {
  padding: 15px 22px 19px;
  border-top: 1px solid var(--line);
  background: #0b0e14;
}

.rq-progress-copy { color: var(--muted); font-size: 10px; }
.rq-progress-copy b { color: #e7edf5; }
.rq-progress-copy span { font-variant-numeric: tabular-nums; }

.rq-footer progress {
  width: 100%;
  height: 4px;
  margin-top: 9px;
  display: block;
  border: 0;
  border-radius: 999px;
  overflow: hidden;
  background: #242a34;
}

.rq-footer progress::-webkit-progress-bar { background: #242a34; }
.rq-footer progress::-webkit-progress-value { background: var(--cyan); }
.rq-footer progress::-moz-progress-bar { background: var(--cyan); }

@media (max-width: 520px) {
  .card { padding: 0; }
  .rq-card { border-width: 0; border-radius: 0; box-shadow: none; }
  .rq-hero { min-height: 196px; padding: 17px; }
  .rq-answer .rq-hero { min-height: 158px; }
  .rq-body { padding: 18px 16px; }
  .rq-footer { padding: 14px 16px 18px; }
  .rq-identity h1 { font-size: 30px; }
  .rq-identity p { font-size: 13px; }
  .rq-question { font-size: 18px; }
  .rq-option { grid-template-columns: 30px minmax(0, 1fr) 16px; padding: 10px; }
  .rq-option-text { font-size: 14px; }
  .rq-kicker { display: none; }
}
"""


FRONT_TEMPLATE = r"""
<main class="rq-shell">
  <article class="rq-card" data-note-id="{{UID}}">
    <header class="rq-hero">
      {{Background}}
      <div class="rq-hero-shade"></div>
      <div class="rq-topline">
        <span class="rq-kicker">RUANKAO · PERSONAL DRILL</span>
        <span class="rq-topic">{{Topic}}</span>
      </div>
      <div class="rq-identity">
        <div><h1>ARCHITECT</h1><p>系统架构设计师 · {{Subject}}</p></div>
        <div class="rq-count"><small>{{Number}}</small><b>{{CardIndex}} / {{CardTotal}}</b></div>
      </div>
    </header>
    <section class="rq-body">
      <div class="rq-meta">
        <span>{{Year}} · {{Season}}</span>
        {{#Recall}}<span class="rq-recall">{{Recall}}</span>{{/Recall}}
        {{#Verified}}<span class="rq-verified">{{Verified}}</span>{{/Verified}}
        {{#Status}}<span class="rq-pending">{{Status}}</span>{{/Status}}
      </div>
      <div class="rq-eyebrow">SINGLE CHOICE · 单项选择</div>
      <h2 class="rq-question">{{Question}}</h2>
      <div class="rq-options">
        <button type="button" class="rq-option" data-key="A"><span class="rq-option-key">A</span><span class="rq-option-text">{{OptionA}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="B"><span class="rq-option-key">B</span><span class="rq-option-text">{{OptionB}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="C"><span class="rq-option-key">C</span><span class="rq-option-text">{{OptionC}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="D"><span class="rq-option-key">D</span><span class="rq-option-text">{{OptionD}}</span><span class="rq-option-mark">✓</span></button>
      </div>
      <div class="rq-selection" aria-live="polite"></div>
    </section>
    <footer class="rq-footer">
      <div class="rq-progress-copy"><b>{{Topic}}</b><span>{{CardIndex}} / {{CardTotal}}</span></div>
      <progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>
    </footer>
  </article>
</main>
<script>
(() => {
  const root = document.querySelector(".rq-card:not(.rq-answer)");
  if (!root) return;
  const storageKey = "ruankao-selection:" + root.dataset.noteId;
  const status = root.querySelector(".rq-selection");
  const options = Array.from(root.querySelectorAll(".rq-option"));
  const setSelected = (key) => {
    options.forEach((item) => item.classList.toggle("is-selected", item.dataset.key === key));
    status.innerHTML = key ? "本次选择：<strong>" + key + "</strong>" : "";
  };
  let selected = "";
  try { selected = sessionStorage.getItem(storageKey) || ""; } catch (error) {}
  setSelected(selected);
  options.forEach((item) => item.addEventListener("click", () => {
    selected = item.dataset.key;
    try { sessionStorage.setItem(storageKey, selected); } catch (error) {}
    setSelected(selected);
  }));
})();
</script>
"""


BACK_TEMPLATE = r"""
<main class="rq-shell">
  <article class="rq-card rq-answer" data-note-id="{{UID}}" data-answer="{{Answer}}">
    <header class="rq-hero">
      {{Background}}
      <div class="rq-hero-shade"></div>
      <div class="rq-topline">
        <span class="rq-kicker">ANSWER · REVIEW</span>
        <span class="rq-topic">{{Topic}}</span>
      </div>
      <div class="rq-identity">
        <div><h1>ARCHITECT</h1><p>系统架构设计师 · 答案解析</p></div>
        <div class="rq-count"><small>{{Number}}</small><b>{{CardIndex}} / {{CardTotal}}</b></div>
      </div>
    </header>
    <section class="rq-body">
      <div class="rq-meta">
        <span>{{Year}} · {{Season}}</span>
        {{#Recall}}<span class="rq-recall">{{Recall}}</span>{{/Recall}}
        {{#Verified}}<span class="rq-verified">{{Verified}}</span>{{/Verified}}
        {{#Status}}<span class="rq-pending">{{Status}}</span>{{/Status}}
      </div>
      <div class="rq-eyebrow">QUESTION · 题目回顾</div>
      <h2 class="rq-question">{{Question}}</h2>
      <div class="rq-options">
        <div class="rq-option" data-key="A"><span class="rq-option-key">A</span><span class="rq-option-text">{{OptionA}}</span><span class="rq-option-mark">✓</span></div>
        <div class="rq-option" data-key="B"><span class="rq-option-key">B</span><span class="rq-option-text">{{OptionB}}</span><span class="rq-option-mark">✓</span></div>
        <div class="rq-option" data-key="C"><span class="rq-option-key">C</span><span class="rq-option-text">{{OptionC}}</span><span class="rq-option-mark">✓</span></div>
        <div class="rq-option" data-key="D"><span class="rq-option-key">D</span><span class="rq-option-text">{{OptionD}}</span><span class="rq-option-mark">✓</span></div>
      </div>
      <div class="rq-answer-block">
        <div class="rq-answer-line">
          <div class="rq-answer-badge"><b>{{Answer}}</b><span>正确答案</span></div>
          <div class="rq-your-answer">本次选择：<b>未记录</b></div>
        </div>
        <div class="rq-analysis"><small>ANSWER ANALYSIS · 答案解析</small>{{Analysis}}</div>
        <div class="rq-knowledge rq-knowledge-zh"><small>KNOWLEDGE · 中文知识点</small>{{KnowledgeZh}}</div>
        <div class="rq-knowledge rq-knowledge-en" lang="en"><small>KNOWLEDGE · ENGLISH NOTES</small>{{KnowledgeEn}}</div>
        <div class="rq-source"><small>SOURCE · 题目来源</small>{{Source}}</div>
      </div>
    </section>
    <footer class="rq-footer">
      <div class="rq-progress-copy"><b>{{Topic}}</b><span>{{CardIndex}} / {{CardTotal}}</span></div>
      <progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>
    </footer>
  </article>
</main>
<script>
(() => {
  const root = document.querySelector(".rq-answer");
  if (!root) return;
  const answer = root.dataset.answer;
  const storageKey = "ruankao-selection:" + root.dataset.noteId;
  let selected = "";
  try { selected = sessionStorage.getItem(storageKey) || ""; } catch (error) {}
  root.querySelectorAll(".rq-option").forEach((item) => {
    if (item.dataset.key === answer) item.classList.add("is-correct");
    if (selected && item.dataset.key === selected && selected !== answer) item.classList.add("is-wrong");
  });
  const label = root.querySelector(".rq-your-answer b");
  if (label) {
    label.textContent = selected || "未记录";
    label.style.color = selected === answer ? "var(--green)" : selected ? "var(--red)" : "var(--muted)";
  }
})();
</script>
"""


FIELDS = [
    "UID",
    "Year",
    "Season",
    "Subject",
    "Number",
    "Topic",
    "Recall",
    "Verified",
    "Status",
    "Question",
    "OptionA",
    "OptionB",
    "OptionC",
    "OptionD",
    "Answer",
    "Analysis",
    "KnowledgeZh",
    "KnowledgeEn",
    "Source",
    "Background",
    "BackgroundSource",
    "CardIndex",
    "CardTotal",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--aphelios-apkg", type=Path, default=DEFAULT_APHELIOS)
    parser.add_argument("--zed-apkg", type=Path, default=DEFAULT_ZED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=20260720)
    return parser.parse_args()


def escaped(value: Any) -> str:
    return html.escape(str(value or ""), quote=True).replace("\n", "<br>")


def load_questions(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = payload if isinstance(payload, list) else payload.get("questions", [])
    complete = []
    for question in questions:
        options = question.get("options") or {}
        if question.get("stem") and question.get("answer") in options and all(
            options.get(key) for key in "ABCD"
        ):
            complete.append(question)
    return complete


def extract_backgrounds(apkg_paths: list[Path], media_dir: Path) -> list[dict[str, str]]:
    backgrounds: list[dict[str, str]] = []
    media_dir.mkdir(parents=True, exist_ok=True)
    for deck_index, apkg_path in enumerate(apkg_paths, start=1):
        with zipfile.ZipFile(apkg_path) as archive:
            media_map = json.loads(archive.read("media"))
            image_items = [
                (entry, filename)
                for entry, filename in media_map.items()
                if Path(filename).suffix.lower() in IMAGE_EXTENSIONS
            ]
            for image_index, (entry, original_name) in enumerate(image_items, start=1):
                suffix = Path(original_name).suffix.lower()
                target_name = f"_ruankao_hero_{deck_index:02d}_{image_index:02d}{suffix}"
                target_path = media_dir / target_name
                target_path.write_bytes(archive.read(entry))
                backgrounds.append(
                    {
                        "filename": target_name,
                        "path": str(target_path),
                        "source_deck": apkg_path.name,
                        "source_media": original_name,
                    }
                )
    if not backgrounds:
        raise RuntimeError("No background images were found in the reference decks.")
    return backgrounds


def make_model() -> genanki.Model:
    return genanki.Model(
        MODEL_ID,
        MODEL_NAME,
        fields=[{"name": field} for field in FIELDS],
        templates=[
            {
                "name": "软考选择题·个人定制",
                "qfmt": FRONT_TEMPLATE,
                "afmt": BACK_TEMPLATE,
            }
        ],
        css=CARD_CSS,
        sort_field_index=0,
    )


def assign_backgrounds(
    questions: list[dict[str, Any]], backgrounds: list[dict[str, str]], seed: int
) -> list[dict[str, str]]:
    pool: list[dict[str, str]] = []
    rng = random.Random(seed)
    while len(pool) < len(questions):
        batch = list(backgrounds)
        rng.shuffle(batch)
        pool.extend(batch)
    return pool[: len(questions)]


def note_fields(
    question: dict[str, Any], background: dict[str, str], index: int, total: int
) -> list[str]:
    options = question["options"]
    recall = "回忆题" if question.get("isRecall") else ""
    verified = "已校验" if question.get("verified") else ""
    status = str(question.get("status") or "")
    if verified and status in {"已校验", "已完成"}:
        status = ""
    values = {
        "UID": question["id"],
        "Year": question.get("year", ""),
        "Season": question.get("season", ""),
        "Subject": question.get("subject", "综合知识"),
        "Number": question.get("number", f"第 {index} 题"),
        "Topic": question.get("topic", "待分类"),
        "Recall": recall,
        "Verified": verified,
        "Status": status,
        "Question": question.get("stem", ""),
        "OptionA": options.get("A", ""),
        "OptionB": options.get("B", ""),
        "OptionC": options.get("C", ""),
        "OptionD": options.get("D", ""),
        "Answer": question.get("answer", ""),
        "Analysis": question.get("analysis", "暂无解析"),
        "KnowledgeZh": question.get("knowledgeZh", "暂无中文知识点"),
        "KnowledgeEn": question.get("knowledgeEn", "No English notes yet."),
        "Source": question.get("source", ""),
        "Background": (
            f'<img class="rq-hero-image" src="{background["filename"]}" alt="">'
        ),
        "BackgroundSource": f'{background["source_deck"]} / {background["source_media"]}',
        "CardIndex": index,
        "CardTotal": total,
    }
    return [
        values[field] if field == "Background" else escaped(values[field])
        for field in FIELDS
    ]


def stable_guid(question_id: str) -> str:
    if question_id == "2021-下半年-综合资料-38c4e4341e-p0006-q16":
        question_id = "2021-下半年-综合资料-38c4e4341e-p0006-q16&17"
    digest = hashlib.sha256(("ruankao-personal-v2:" + question_id).encode("utf-8")).hexdigest()
    return digest[:20]


def render_template(template: str, fields: dict[str, str]) -> str:
    rendered = template
    for field in ("Recall", "Verified", "Status"):
        start = "{{#" + field + "}}"
        end = "{{/" + field + "}}"
        while start in rendered and end in rendered:
            prefix, rest = rendered.split(start, 1)
            block, suffix = rest.split(end, 1)
            rendered = prefix + (block if fields.get(field) else "") + suffix
    for name, value in fields.items():
        rendered = rendered.replace("{{" + name + "}}", value)
    return rendered


def write_preview(
    output_dir: Path,
    sample_fields: dict[str, str],
) -> Path:
    preview_fields = dict(sample_fields)
    preview_fields["Background"] = preview_fields["Background"].replace(
        'src="', 'src="media/', 1
    )
    front = render_template(FRONT_TEMPLATE, preview_fields)
    back = render_template(BACK_TEMPLATE, preview_fields)
    preview_path = output_dir / "卡组样式预览.html"
    preview_path.write_text(
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<style>{CARD_CSS}</style><style>body{{margin:0}}.preview-label{{max-width:820px;margin:18px auto 8px;padding:0 10px;color:#79ddf2;font:700 12px sans-serif}}</style>"
        "</head><body class=\"card\"><div class=\"preview-label\">正面预览</div>"
        f"{front}<div class=\"preview-label\">反面预览</div>{back}</body></html>",
        encoding="utf-8",
    )
    return preview_path


def main() -> int:
    args = parse_args()
    for required in (args.questions, args.aphelios_apkg, args.zed_apkg):
        if not required.exists():
            raise FileNotFoundError(required)

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    media_dir = output.parent / "media"
    backgrounds = extract_backgrounds([args.aphelios_apkg, args.zed_apkg], media_dir)
    questions = load_questions(args.questions)
    if not questions:
        raise RuntimeError("No complete A-D questions were found.")

    assigned = assign_backgrounds(questions, backgrounds, args.seed)
    model = make_model()
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    mappings = []
    first_field_map: dict[str, str] | None = None

    for index, (question, background) in enumerate(zip(questions, assigned), start=1):
        fields = note_fields(question, background, index, len(questions))
        note = genanki.Note(
            model=model,
            fields=fields,
            tags=[
                "ruankao",
                "system_architect",
                f'year_{question.get("year", "unknown")}',
                "recall" if question.get("isRecall") else "official",
            ],
            guid=stable_guid(str(question["id"])),
        )
        deck.add_note(note)
        mappings.append(
            {
                "question_id": question["id"],
                "index": index,
                "topic": question.get("topic"),
                "background": background["filename"],
                "background_source": background["source_media"],
            }
        )
        if first_field_map is None:
            first_field_map = dict(zip(FIELDS, fields))

    package = genanki.Package(deck)
    package.media_files = [background["path"] for background in backgrounds]
    package.write_to_file(str(output))

    preview = write_preview(output.parent, first_field_map or {})
    manifest = {
        "deck": DECK_NAME,
        "output": str(output),
        "question_count": len(questions),
        "background_count": len(backgrounds),
        "seed": args.seed,
        "backgrounds": backgrounds,
        "assignments": mappings,
        "preview": str(preview),
    }
    (output.parent / "build-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    instructions = output.parent / "使用说明.md"
    instructions.write_text(
        "# 系统架构设计师个人定制 Anki 卡组\n\n"
        f"- 卡片：{len(questions)} 张选择题\n"
        f"- 背景：{len(backgrounds)} 张，来自用户提供的两个参考卡组\n"
        "- 交互：正面可点击 A-D 记录本次选择，翻面后显示正确答案、解析和中英文知识点\n"
        "- 提示：回忆题和待校验题已在卡面明确标记\n\n"
        "在 Anki 中选择“导入”，然后选择 `.apkg` 文件即可。\n",
        encoding="utf-8",
    )

    print(json.dumps({"apkg": str(output), "notes": len(questions), "media": len(backgrounds), "preview": str(preview)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
