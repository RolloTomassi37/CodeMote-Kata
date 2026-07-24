"""Build the complete curated multiple-choice bank with the Focus Sheet model."""

from __future__ import annotations

import argparse
import hashlib
import json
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

from build_focus_sheet_sample import MODEL_NAME, make_model, stable_guid  # noqa: E402
from focus_sheet_template import (  # noqa: E402
    BACK_TEMPLATE,
    CARD_CSS,
    FIELD_NAMES,
    FRONT_TEMPLATE,
    build_fields,
    render_preview,
)


DECK_ROOT = "软考高级::系统架构设计师::Focus Sheet 全量选择题"
APKG_NAME = "Codemote-Kata_系统架构设计师_Focus-Sheet_全量选择题.apkg"
PREVIEW_NAME = "Focus-Sheet-全量选择题预览.html"
MANIFEST_NAME = "build-manifest.json"
REPORT_NAME = "题库覆盖报告.md"
ENRICHMENT_GLOB = "focus-sheet-*.json"
DEFAULT_QUESTIONS = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_ENRICHMENT_DIR = PROJECT_ROOT / "data" / "anki"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "anki" / "focus-sheet-all"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument(
        "--enrichment-dir",
        type=Path,
        default=DEFAULT_ENRICHMENT_DIR,
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def question_sort_key(question: dict[str, Any]) -> tuple[Any, ...]:
    year = int(question.get("year") or 0)
    season_rank = {"下半年": 0, "上半年": 1}.get(
        str(question.get("season") or ""),
        2,
    )
    number_match = re.search(r"\d+", str(question.get("number") or ""))
    number = int(number_match.group()) if number_match else 0
    return (
        -year,
        season_rank,
        str(question.get("sourceId") or ""),
        int(question.get("sourcePage") or 0),
        number,
        str(question.get("id") or ""),
    )


def load_questions(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = payload if isinstance(payload, list) else payload.get("questions", [])
    if not isinstance(questions, list):
        raise ValueError("question payload must be a list")

    errors: list[str] = []
    identifiers: set[str] = set()
    for index, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            errors.append(f"item {index} is not an object")
            continue
        uid = str(question.get("id") or "").strip()
        if not uid:
            errors.append(f"item {index} has no id")
        elif uid in identifiers:
            errors.append(f"duplicate id: {uid}")
        else:
            identifiers.add(uid)

        options = question.get("options")
        answer = str(question.get("answer") or "")
        if not str(question.get("stem") or "").strip():
            errors.append(f"{uid or index}: missing stem")
        if not isinstance(options, dict) or any(
            not str(options.get(key) or "").strip() for key in "ABCD"
        ):
            errors.append(f"{uid or index}: incomplete A-D options")
        elif answer not in options:
            errors.append(f"{uid or index}: answer does not match an option")

    if errors:
        preview = "; ".join(errors[:10])
        suffix = f"; and {len(errors) - 10} more" if len(errors) > 10 else ""
        raise ValueError(preview + suffix)
    return sorted(questions, key=question_sort_key)


def load_enrichments(directory: Path) -> dict[str, dict[str, Any]]:
    enrichments: dict[str, dict[str, Any]] = {}
    if not directory.exists():
        return enrichments
    for path in sorted(directory.glob(ENRICHMENT_GLOB)):
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            if not isinstance(item, dict):
                raise ValueError(f"enrichment must be an object: {path}")
            uid = str(item.get("uid") or "").strip()
            if not uid:
                raise ValueError(f"enrichment has no uid: {path}")
            if uid in enrichments:
                raise ValueError(f"duplicate enrichment uid: {uid}")
            forbidden = {"id", "stem", "options", "answer"}.intersection(item)
            if forbidden:
                raise ValueError(
                    f"enrichment {uid} overrides canonical fields: "
                    + ", ".join(sorted(forbidden))
                )
            enrichments[uid] = {**item, "_sourcePath": str(path.resolve())}
    return enrichments


def stable_deck_id(year: int) -> int:
    digest = hashlib.sha256(
        f"codemote-focus-sheet-year-v1:{year}".encode("utf-8")
    ).hexdigest()
    return 1_600_000_000 + int(digest[:7], 16)


def tag_value(prefix: str, value: Any) -> str:
    normalized = re.sub(r"[^\w]+", "_", str(value or "").strip(), flags=re.UNICODE)
    return f"{prefix}::{normalized.strip('_') or 'unknown'}"


def resolve_diagram(
    enrichment: dict[str, Any],
    enrichment_dir: Path,
) -> Path | None:
    relative = str(enrichment.get("diagramPath") or "").strip()
    if not relative:
        return None
    root = enrichment_dir.resolve()
    source = (root / relative).resolve()
    if not source.is_relative_to(root):
        raise ValueError(f"diagram escapes enrichment directory: {relative}")
    if not source.is_file():
        raise FileNotFoundError(source)
    return source


def copy_media(source: Path, output_dir: Path, copied: dict[str, Path]) -> Path:
    target = output_dir / source.name
    existing = copied.get(target.name)
    if existing is not None and existing.read_bytes() != source.read_bytes():
        raise ValueError(f"media basename collision: {target.name}")
    if existing is None:
        shutil.copy2(source, target)
        copied[target.name] = target
    return target


def merge_card_data(
    question: dict[str, Any],
    enrichment: dict[str, Any] | None,
    index: int,
    total: int,
) -> dict[str, Any]:
    merged = dict(question)
    if enrichment:
        merged.update(
            {
                key: value
                for key, value in enrichment.items()
                if key not in {"uid", "diagramPath", "_sourcePath"}
            }
        )
    merged["cardIndex"] = index
    merged["cardTotal"] = total
    merged.setdefault("displayTopic", question.get("topic") or "待分类")
    return merged


def write_preview(
    output_dir: Path,
    fields: dict[str, str],
) -> Path:
    front = render_preview(FRONT_TEMPLATE, fields)
    back = render_preview(BACK_TEMPLATE, fields)
    preview = output_dir / PREVIEW_NAME
    preview.write_text(
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Codemote-kata · Focus Sheet 全量选择题预览</title>"
        f"<style>{CARD_CSS}</style>"
        "<style>body{margin:0}.preview-label{max-width:760px;margin:18px auto 8px;"
        "padding:0 12px;font:700 13px sans-serif}</style>"
        "</head><body class=\"card\">"
        "<div class=\"preview-label\">Front</div>"
        f"{front}<div class=\"preview-label\">Back</div>{back}</body></html>\n",
        encoding="utf-8",
    )
    return preview


def coverage_counts(
    questions: list[dict[str, Any]],
    enrichments: dict[str, dict[str, Any]],
) -> dict[str, int]:
    matched = [
        enrichments[str(question["id"])]
        for question in questions
        if str(question["id"]) in enrichments
    ]
    return {
        "analysis": sum(bool(str(item.get("analysis") or "").strip()) for item in questions),
        "knowledgeZh": sum(
            bool(str(item.get("knowledgeZh") or "").strip()) for item in questions
        ),
        "knowledgeEn": sum(
            bool(str(item.get("knowledgeEn") or "").strip()) for item in questions
        ),
        "recall": sum(bool(item.get("isRecall")) for item in questions),
        "verified": sum(bool(item.get("verified")) for item in questions),
        "richEnrichment": len(matched),
        "codexAnalysisZh": sum(bool(item.get("codexAnalysisZh")) for item in matched),
        "technicalNotesEn": sum(bool(item.get("technicalNotesEn")) for item in matched),
        "diagramMedia": sum(bool(item.get("diagramPath")) for item in matched),
    }


def write_report(
    output_dir: Path,
    question_count: int,
    year_counts: Counter[int],
    coverage: dict[str, int],
    media_count: int,
) -> Path:
    rows = "\n".join(
        f"| {year} | {count} |" for year, count in sorted(year_counts.items(), reverse=True)
    )
    report = output_dir / REPORT_NAME
    report.write_text(
        "# Focus Sheet 全量选择题覆盖报告\n\n"
        f"- 正式选择题：{question_count} 张\n"
        f"- 年份子牌组：{len(year_counts)} 个\n"
        f"- 已有基础解析：{coverage['analysis']} 张\n"
        f"- 已有中文知识点：{coverage['knowledgeZh']} 张\n"
        f"- 已有英文知识点：{coverage['knowledgeEn']} 张\n"
        f"- AI 中文深度解析：{coverage['codexAnalysisZh']} 张\n"
        f"- English Technical Notes：{coverage['technicalNotesEn']} 张\n"
        f"- 本地媒体：{media_count} 个\n\n"
        "缺失的可选解析层会在卡面自动隐藏，不显示空白区块。\n\n"
        "| 年份 | 卡片数 |\n"
        "| --- | ---: |\n"
        f"{rows}\n",
        encoding="utf-8",
    )
    return report


def build_deck(
    questions_path: Path,
    enrichment_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    questions = load_questions(questions_path)
    enrichments = load_enrichments(enrichment_dir)
    question_ids = {str(question["id"]) for question in questions}
    unmatched = sorted(set(enrichments) - question_ids)
    if unmatched:
        raise ValueError(f"enrichments do not match canonical questions: {unmatched[:5]}")

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    model = make_model()
    decks: dict[int, genanki.Deck] = {}
    media: dict[str, Path] = {}
    preview_fields: dict[str, str] | None = None
    preview_is_enriched = False
    total = len(questions)

    for index, question in enumerate(questions, start=1):
        uid = str(question["id"])
        year = int(question.get("year") or 0)
        enrichment = enrichments.get(uid)
        diagram = (
            resolve_diagram(enrichment, enrichment_dir)
            if enrichment is not None
            else None
        )
        copied_diagram = (
            copy_media(diagram, output_dir, media) if diagram is not None else None
        )
        merged = merge_card_data(question, enrichment, index, total)
        fields = build_fields(merged, copied_diagram.name if copied_diagram else "")
        if tuple(fields) != FIELD_NAMES:
            raise ValueError(f"field order mismatch for {uid}")

        deck = decks.setdefault(
            year,
            genanki.Deck(stable_deck_id(year), f"{DECK_ROOT}::{year}"),
        )
        primary_topic = str(question.get("topic") or "待分类").split("/", 1)[0].strip()
        status_tag = "verified" if question.get("verified") else "pending_review"
        note = genanki.Note(
            model=model,
            fields=[fields[field] for field in FIELD_NAMES],
            guid=stable_guid(uid),
            tags=[
                "ruankao",
                "system_architect",
                "focus_sheet",
                tag_value("year", year),
                tag_value("topic", primary_topic),
                "recall" if question.get("isRecall") else "official",
                status_tag,
            ],
        )
        deck.add_note(note)
        if preview_fields is None or (enrichment is not None and not preview_is_enriched):
            preview_fields = fields
            if enrichment is not None:
                preview_is_enriched = True

    apkg = output_dir / APKG_NAME
    package = genanki.Package([decks[year] for year in sorted(decks, reverse=True)])
    package.media_files = [str(media[name]) for name in sorted(media)]
    package.write_to_file(str(apkg))

    if preview_fields is None:
        raise RuntimeError("no questions were available for preview")
    preview = write_preview(output_dir, preview_fields)
    year_counts = Counter(int(question.get("year") or 0) for question in questions)
    coverage = coverage_counts(questions, enrichments)
    report = write_report(output_dir, total, year_counts, coverage, len(media))
    manifest = {
        "apkg": str(apkg.resolve()),
        "preview": str(preview.resolve()),
        "report": str(report.resolve()),
        "questionSource": str(questions_path.resolve()),
        "questionCount": total,
        "cardCount": total,
        "subdeckCount": len(decks),
        "deckRoot": DECK_ROOT,
        "modelName": MODEL_NAME,
        "fieldCount": len(FIELD_NAMES),
        "mediaCount": len(media),
        "mediaFiles": sorted(media),
        "coverage": coverage,
        "years": [
            {
                "year": year,
                "count": year_counts[year],
                "deckName": f"{DECK_ROOT}::{year}",
            }
            for year in sorted(year_counts, reverse=True)
        ],
    }
    manifest_path = output_dir / MANIFEST_NAME
    manifest["manifest"] = str(manifest_path.resolve())
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    args = parse_args()
    manifest = build_deck(
        args.questions,
        args.enrichment_dir,
        args.output_dir,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
