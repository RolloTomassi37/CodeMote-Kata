from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import re
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_DEPS = PROJECT_ROOT / "output" / "anki" / ".deps"
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))

import genanki  # noqa: E402

from build_personal_anki import (  # noqa: E402
    CARD_CSS as BASE_CARD_CSS,
    DEFAULT_APHELIOS,
    DEFAULT_ZED,
    extract_backgrounds,
)


DEFAULT_QUESTIONS = PROJECT_ROOT / "data" / "overtake-history-classified.json"
DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "output"
    / "anki"
    / "overtake-classified"
    / "系统架构设计师_2009-2016历史真题_按题型分类_V1.apkg"
)
MODEL_ID = 2107202701
MODEL_NAME = "系统架构设计师·历史真题分类版 v1"
DECK_ROOT = "软考高级::系统架构设计师::2009-2016历史真题"

CATEGORY_ORDER = [
    "计算机组成与体系结构",
    "操作系统",
    "数据库系统",
    "计算机网络",
    "系统性能评价",
    "信息系统基础知识",
    "开发方法",
    "系统分析与设计方法",
    "软件架构设计",
    "设计模式",
    "测试评审方法",
    "嵌入式系统设计",
    "开发管理",
    "基于中间件的开发",
    "安全性和保密性设计",
    "系统的可靠性分析与设计",
    "软件的知识产权保护",
    "标准化知识",
    "应用数学",
    "专业英语",
]

FIELDS = [
    "UID",
    "Year",
    "Season",
    "Number",
    "Category",
    "CategoryEn",
    "QuestionType",
    "QuestionTypeEn",
    "Status",
    "Question",
    "QuestionMedia",
    "OptionA",
    "OptionB",
    "OptionC",
    "OptionD",
    "Answer",
    "Analysis",
    "AnalysisMedia",
    "Source",
    "SourceRevision",
    "Background",
    "CardIndex",
    "CardTotal",
    "CategoryIndex",
    "CategoryTotal",
]

CARD_CSS = BASE_CARD_CSS + r"""
.rq-category-en {
  margin-top: 5px;
  color: #aeb7c4;
  font-size: 10px;
  line-height: 1.4;
}

.rq-content-media {
  display: grid;
  gap: 10px;
  margin: 12px 0 18px;
}

.rq-content-image,
.rq-option-image {
  display: block;
  width: auto;
  max-width: 100%;
  height: auto;
  margin: 0 auto;
  border: 1px solid rgba(210, 222, 237, 0.18);
  border-radius: 6px;
  background: #fff;
}

.rq-option-text .rq-option-image {
  max-height: 220px;
  margin: 4px 0;
}

.rq-classification {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 9px;
}

.rq-classification > div {
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: #0c1017;
}

.rq-classification small {
  display: block;
  margin-bottom: 5px;
  color: var(--cyan);
  font-size: 9px;
  font-weight: 800;
}

.rq-classification b {
  display: block;
  color: #edf2f8;
  font-size: 12px;
  line-height: 1.45;
}

.rq-classification span {
  display: block;
  margin-top: 4px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.4;
}

@media (max-width: 520px) {
  .rq-classification { grid-template-columns: 1fr; }
  .rq-identity h1 { font-size: 29px; }
  .rq-question { font-size: 18px; }
}
"""

FRONT_TEMPLATE = r"""
<main class="rq-shell">
  <article class="rq-card" data-note-id="{{UID}}">
    <header class="rq-hero">
      {{Background}}
      <div class="rq-hero-shade"></div>
      <div class="rq-topline">
        <span class="rq-kicker">2009-2016 · 历年真题</span>
        <span class="rq-topic">{{Category}}</span>
      </div>
      <div class="rq-identity">
        <div>
          <h1>ARCHITECT</h1>
          <p>{{QuestionType}}</p>
          <div class="rq-category-en">{{CategoryEn}} · {{QuestionTypeEn}}</div>
        </div>
        <div class="rq-count"><small>{{Number}}</small><b>{{CategoryIndex}} / {{CategoryTotal}}</b></div>
      </div>
    </header>
    <section class="rq-body">
      <div class="rq-meta">
        <span>{{Year}} · {{Season}}</span>
        <span>{{QuestionType}}</span>
        <span class="rq-pending">{{Status}}</span>
      </div>
      <div class="rq-eyebrow">SINGLE CHOICE · 单项选择</div>
      <h2 class="rq-question">{{Question}}</h2>
      {{QuestionMedia}}
      <div class="rq-options">
        <button type="button" class="rq-option" data-key="A"><span class="rq-option-key">A</span><span class="rq-option-text">{{OptionA}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="B"><span class="rq-option-key">B</span><span class="rq-option-text">{{OptionB}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="C"><span class="rq-option-key">C</span><span class="rq-option-text">{{OptionC}}</span><span class="rq-option-mark">✓</span></button>
        <button type="button" class="rq-option" data-key="D"><span class="rq-option-key">D</span><span class="rq-option-text">{{OptionD}}</span><span class="rq-option-mark">✓</span></button>
      </div>
      <div class="rq-selection">本次选择：<strong>尚未选择</strong></div>
    </section>
    <footer class="rq-footer">
      <div class="rq-progress-copy"><b>{{Category}}</b><span>{{CardIndex}} / {{CardTotal}}</span></div>
      <progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>
    </footer>
  </article>
</main>
<script>
(() => {
  const root = document.querySelector(".rq-card");
  if (!root) return;
  const storageKey = "ruankao-history-selection:" + root.dataset.noteId;
  const options = root.querySelectorAll(".rq-option");
  const label = root.querySelector(".rq-selection strong");
  let selected = "";
  try { selected = sessionStorage.getItem(storageKey) || ""; } catch (error) {}
  const paint = () => {
    options.forEach((item) => item.classList.toggle("is-selected", item.dataset.key === selected));
    if (label) label.textContent = selected || "尚未选择";
  };
  paint();
  options.forEach((item) => item.addEventListener("click", () => {
    selected = item.dataset.key;
    try { sessionStorage.setItem(storageKey, selected); } catch (error) {}
    paint();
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
        <span class="rq-kicker">ANSWER · 答案解析</span>
        <span class="rq-topic">{{Category}}</span>
      </div>
      <div class="rq-identity">
        <div><h1>ARCHITECT</h1><p>{{QuestionType}}</p><div class="rq-category-en">{{CategoryEn}} · {{QuestionTypeEn}}</div></div>
        <div class="rq-count"><small>{{Number}}</small><b>{{CategoryIndex}} / {{CategoryTotal}}</b></div>
      </div>
    </header>
    <section class="rq-body">
      <div class="rq-meta"><span>{{Year}} · {{Season}}</span><span>{{QuestionType}}</span><span class="rq-pending">{{Status}}</span></div>
      <div class="rq-eyebrow">QUESTION · 题目回顾</div>
      <h2 class="rq-question">{{Question}}</h2>
      {{QuestionMedia}}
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
        {{AnalysisMedia}}
        <div class="rq-classification">
          <div><small>KNOWLEDGE DOMAIN</small><b>{{Category}}</b><span>{{CategoryEn}}</span></div>
          <div><small>QUESTION TYPE</small><b>{{QuestionType}}</b><span>{{QuestionTypeEn}}</span></div>
        </div>
        <div class="rq-source"><small>SOURCE · 题目来源</small>{{Source}}<br>上游版本：{{SourceRevision}}</div>
      </div>
    </section>
    <footer class="rq-footer">
      <div class="rq-progress-copy"><b>{{Category}}</b><span>{{CardIndex}} / {{CardTotal}}</span></div>
      <progress value="{{CardIndex}}" max="{{CardTotal}}"></progress>
    </footer>
  </article>
</main>
<script>
(() => {
  const root = document.querySelector(".rq-answer");
  if (!root) return;
  const answer = root.dataset.answer;
  const storageKey = "ruankao-history-selection:" + root.dataset.noteId;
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build classified overtake history Anki deck")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--aphelios-apkg", type=Path, default=DEFAULT_APHELIOS)
    parser.add_argument("--zed-apkg", type=Path, default=DEFAULT_ZED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=20260721)
    return parser.parse_args()


def escaped(value: Any) -> str:
    return html.escape(str(value or ""), quote=True).replace("\n", "<br>")


def media_html(paths: list[str], class_name: str, wrapper: bool = True) -> str:
    images = "".join(
        f'<img class="{class_name}" src="{html.escape(Path(path).name, quote=True)}" alt="">'
        for path in dict.fromkeys(paths)
    )
    if not images:
        return ""
    return f'<div class="rq-content-media">{images}</div>' if wrapper else images


def option_html(question: dict[str, Any], key: str) -> str:
    text = escaped(question.get("options", {}).get(key, ""))
    images = media_html(question.get("optionMedia", {}).get(key, []), "rq-option-image", False)
    return text + images


def copy_question_media(questions: list[dict[str, Any]], media_dir: Path) -> list[Path]:
    copied: dict[str, Path] = {}
    for question in questions:
        references = list(question.get("questionMedia", [])) + list(question.get("analysisMedia", []))
        for values in question.get("optionMedia", {}).values():
            references.extend(values)
        for relative in references:
            source = PROJECT_ROOT / relative
            if not source.is_file():
                raise FileNotFoundError(source)
            target = media_dir / source.name
            if target.name in copied and copied[target.name].read_bytes() != source.read_bytes():
                raise ValueError(f"media basename collision: {target.name}")
            if not target.exists() or target.read_bytes() != source.read_bytes():
                shutil.copy2(source, target)
            copied[target.name] = target
    return sorted(copied.values(), key=lambda path: path.name)


def make_model() -> genanki.Model:
    return genanki.Model(
        MODEL_ID,
        MODEL_NAME,
        fields=[{"name": field} for field in FIELDS],
        templates=[{"name": "历史真题分类选择题", "qfmt": FRONT_TEMPLATE, "afmt": BACK_TEMPLATE}],
        css=CARD_CSS,
        sort_field_index=0,
    )


def deck_id(category: str) -> int:
    digest = hashlib.sha256(("ruankao-history-deck:" + category).encode("utf-8")).hexdigest()
    return 1_500_000_000 + int(digest[:7], 16)


def stable_guid(question_id: str) -> str:
    digest = hashlib.sha256(("ruankao-history-classified-v1:" + question_id).encode("utf-8")).hexdigest()
    return digest[:20]


def tag_value(prefix: str, value: str) -> str:
    safe = re.sub(r"[\s,，;；]+", "_", value.strip())
    return f"{prefix}::{safe}"


def field_values(
    question: dict[str, Any],
    background: dict[str, str],
    global_index: int,
    total: int,
    category_index: int,
    category_total: int,
) -> list[str]:
    option_refs = {
        path for values in question.get("optionMedia", {}).values() for path in values
    }
    question_media = [
        path for path in question.get("questionMedia", []) if path not in option_refs
    ]
    values = {
        "UID": escaped(question["id"]),
        "Year": escaped(question.get("year", "")),
        "Season": escaped(question.get("season", "")),
        "Number": escaped(question.get("number", "")),
        "Category": escaped(question.get("primaryCategory", "")),
        "CategoryEn": escaped(question.get("categoryEn", "")),
        "QuestionType": escaped(question.get("questionType", "")),
        "QuestionTypeEn": escaped(question.get("questionTypeEn", "")),
        "Status": escaped(question.get("status", "")),
        "Question": escaped(question.get("stem", "")),
        "QuestionMedia": media_html(question_media, "rq-content-image"),
        "OptionA": option_html(question, "A"),
        "OptionB": option_html(question, "B"),
        "OptionC": option_html(question, "C"),
        "OptionD": option_html(question, "D"),
        "Answer": escaped(question.get("answer", "")),
        "Analysis": escaped(question.get("analysis", "")),
        "AnalysisMedia": media_html(question.get("analysisMedia", []), "rq-content-image"),
        "Source": escaped(question.get("source", "")),
        "SourceRevision": escaped(question.get("sourceRevision", "")),
        "Background": f'<img class="rq-hero-image" src="{background["filename"]}" alt="">',
        "CardIndex": str(global_index),
        "CardTotal": str(total),
        "CategoryIndex": str(category_index),
        "CategoryTotal": str(category_total),
    }
    return [values[field] for field in FIELDS]


def render_template(template: str, fields: dict[str, str], preview: bool = False) -> str:
    rendered = template
    for name, value in fields.items():
        rendered = rendered.replace("{{" + name + "}}", value)
    if preview:
        rendered = rendered.replace('src="', 'src="media/')
    return rendered


def write_preview(
    output_dir: Path,
    fields: dict[str, str],
    filename: str = "卡组样式预览.html",
    title: str = "普通题",
) -> Path:
    front = render_template(FRONT_TEMPLATE, fields, True)
    back = render_template(BACK_TEMPLATE, fields, True)
    output = output_dir / filename
    output.write_text(
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<style>{CARD_CSS}</style><style>body{{margin:0}}.preview-label{{max-width:820px;margin:18px auto 8px;padding:0 10px;color:#79ddf2;font:700 12px sans-serif}}</style>"
        f"</head><body class=\"card\"><div class=\"preview-label\">{title} · 正面预览</div>"
        f"{front}<div class=\"preview-label\">反面预览</div>{back}</body></html>",
        encoding="utf-8",
    )
    return output


def main() -> None:
    args = parse_args()
    for required in (args.questions, args.aphelios_apkg, args.zed_apkg):
        if not required.exists():
            raise FileNotFoundError(required)
    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    if len(questions) != 600:
        raise ValueError(f"expected 600 classified questions, found {len(questions)}")
    questions.sort(
        key=lambda item: (
            CATEGORY_ORDER.index(item["primaryCategory"]),
            item["year"],
            int(item["number"].split()[1]),
        )
    )

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    media_dir = output.parent / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    backgrounds = extract_backgrounds([args.aphelios_apkg, args.zed_apkg], media_dir)
    question_media = copy_question_media(questions, media_dir)
    rng = random.Random(args.seed)
    background_assignments: list[dict[str, str]] = []
    while len(background_assignments) < len(questions):
        batch = list(backgrounds)
        rng.shuffle(batch)
        background_assignments.extend(batch)
    background_assignments = background_assignments[: len(questions)]

    category_counts = Counter(item["primaryCategory"] for item in questions)
    decks = {
        category: genanki.Deck(
            deck_id(category),
            f"{DECK_ROOT}::{CATEGORY_ORDER.index(category) + 1:02d} {category}",
        )
        for category in CATEGORY_ORDER
        if category_counts[category]
    }
    category_indexes: Counter[str] = Counter()
    model = make_model()
    assignments: list[dict[str, Any]] = []
    first_fields: dict[str, str] | None = None
    first_image_option_fields: dict[str, str] | None = None
    for global_index, (question, background) in enumerate(
        zip(questions, background_assignments), start=1
    ):
        category = question["primaryCategory"]
        category_indexes[category] += 1
        fields = field_values(
            question,
            background,
            global_index,
            len(questions),
            category_indexes[category],
            category_counts[category],
        )
        tags = [
            "ruankao",
            "system_architect",
            "history_2009_2016",
            f'year::{question["year"]}',
            tag_value("category", category),
            tag_value("type", question["questionType"]),
        ]
        tags.extend(tag_value("category", value) for value in question.get("categories", [])[1:])
        note = genanki.Note(
            model=model,
            fields=fields,
            tags=tags,
            guid=stable_guid(question["id"]),
        )
        decks[category].add_note(note)
        assignments.append(
            {
                "questionId": question["id"],
                "category": category,
                "questionType": question["questionType"],
                "deck": decks[category].name,
                "background": background["filename"],
            }
        )
        if first_fields is None:
            first_fields = dict(zip(FIELDS, fields))
        populated_option_media = sum(
            bool(paths) for paths in question.get("optionMedia", {}).values()
        )
        if first_image_option_fields is None and populated_option_media == 4:
            first_image_option_fields = dict(zip(FIELDS, fields))

    package = genanki.Package(list(decks.values()))
    media_paths = [Path(item["path"]) for item in backgrounds] + question_media
    package.media_files = [str(path) for path in dict.fromkeys(media_paths)]
    package.write_to_file(str(output))
    preview = write_preview(output.parent, first_fields or {})
    image_option_preview = write_preview(
        output.parent,
        first_image_option_fields or first_fields or {},
        "卡组图片选项预览.html",
        "图片选项题",
    )

    manifest = {
        "deckRoot": DECK_ROOT,
        "output": str(output),
        "questionCount": len(questions),
        "subdeckCount": len(decks),
        "categoryCounts": dict(category_counts),
        "questionTypeCounts": dict(Counter(item["questionType"] for item in questions)),
        "backgroundCount": len(backgrounds),
        "questionMediaCount": len(question_media),
        "packageMediaCount": len(media_paths),
        "seed": args.seed,
        "previews": [str(preview), str(image_option_preview)],
        "assignments": assignments,
    }
    (output.parent / "build-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output.parent / "使用说明.md").write_text(
        "# 系统架构设计师 2009-2016 历史真题 Anki 卡组\n\n"
        "- 共 600 道单项选择题。\n"
        "- 按 19 个知识领域拆分为 Anki 子牌组。\n"
        "- 题目形式以标签保存，可在 Anki 中按 `type::` 搜索。\n"
        "- 题干、选项和解析图片均已打包，卡片不依赖网络。\n"
        "- 所有题目仍属于历史候选层，人工修正和图片转写题在卡面保留状态标记。\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "apkg": str(output),
                "notes": len(questions),
                "subdecks": len(decks),
                "media": len(media_paths),
                "preview": str(preview),
                "imageOptionPreview": str(image_option_preview),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
