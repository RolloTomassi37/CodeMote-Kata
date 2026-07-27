#!/usr/bin/env python3
"""Classify OCR question drafts by recovery effort and source evidence."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "data" / "questions-draft.json"
READY = ROOT / "backend" / "seed" / "questions.json"
CURATION = ROOT / "data" / "question-curation-v1.json"
RECOVERY = ROOT / "data" / "question-recovery-batch-1.json"
JSON_OUTPUT = ROOT / "data" / "draft-recovery-classification.json"
MARKDOWN_OUTPUT = ROOT / "docs" / "draft-recovery-plan.md"

CATEGORY_META = {
    "already_curated": ("已进入正式题库", "DONE", "保留草稿用于来源追溯"),
    "partially_recovered": ("部分复原，仍有子题缺失", "P1", "保留已恢复子题，继续查找缺失题面"),
    "complete_single_review": ("四选项完整，待人工校对", "P0", "逐页核对后可直接晋升"),
    "multi_question_block": ("多题粘连或复合答案", "P1", "按题号拆分并重建独立选项"),
    "missing_1_option": ("缺 1 个选项", "P1", "对照同页版面补齐一个选项"),
    "missing_2_options": ("缺 2 个选项", "P2", "结合页面图像重排选项"),
    "missing_3_options": ("仅识别 1 个选项", "P3", "需要页面级重建或表格识别"),
}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalized_answer(value: Any) -> str:
    answer = str(value or "").strip().upper()
    for separator in ("、", ",", "，", "/", " "):
        answer = answer.replace(separator, "")
    return answer


def classify(draft: dict[str, Any], curated_ids: set[str], partial_ids: set[str]) -> str:
    if draft["id"] in curated_ids:
        return "already_curated"
    if draft["id"] in partial_ids:
        return "partially_recovered"
    answer = normalized_answer(draft.get("answer"))
    options = draft.get("options") or {}
    if len(answer) != 1 or "&" in str(draft.get("number", "")):
        return "multi_question_block"
    if set(options) == set("ABCD") and answer in options:
        return "complete_single_review"
    missing = 4 - len(options)
    if missing <= 1:
        return "missing_1_option"
    if missing == 2:
        return "missing_2_options"
    return "missing_3_options"


def build_report() -> dict[str, Any]:
    drafts = load(DRAFTS)
    ready = load(READY)
    curation = load(CURATION)
    curated_ids = {item["id"] for item in ready} | set(curation.get("removeIds", []))
    partial_ids: set[str] = set()
    if RECOVERY.exists():
        recovery = load(RECOVERY)
        curated_ids.update(recovery.get("completedDraftIds", []))
        partial_ids.update(item["id"] for item in recovery.get("partialDrafts", []))
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    by_year: dict[int, Counter[str]] = defaultdict(Counter)

    for draft in drafts:
        category = classify(draft, curated_ids, partial_ids)
        title, priority, action = CATEGORY_META[category]
        options = draft.get("options") or {}
        answer = normalized_answer(draft.get("answer"))
        flags: list[str] = []
        if draft.get("number") == "第 0 题":
            flags.append("题号识别异常")
        if len(answer) > 1:
            flags.append(f"复合答案 {answer}")
        if not str(draft.get("analysis", "")).strip():
            flags.append("解析为空")
        if len(str(draft.get("stem", "")).strip()) < 15:
            flags.append("题干过短")
        row = {
            "id": draft["id"],
            "year": draft["year"],
            "sourceId": draft["sourceId"],
            "sourcePage": draft["sourcePage"],
            "number": draft["number"],
            "category": category,
            "categoryLabel": title,
            "priority": priority,
            "action": action,
            "optionCount": len(options),
            "optionKeys": sorted(options),
            "answer": answer,
            "flags": flags,
        }
        rows.append(row)
        counts[category] += 1
        by_year[draft["year"]][category] += 1

    return {
        "version": "1.0.0",
        "generatedOn": "2026-07-21",
        "summary": {
            "totalDraftBlocks": len(drafts),
            "alreadyCuratedBlocks": counts["already_curated"],
            "pendingRecoveryBlocks": len(drafts) - counts["already_curated"],
            "countsByCategory": dict(counts),
            "countsByYear": {str(year): dict(values) for year, values in sorted(by_year.items())},
        },
        "categories": {
            key: {"label": value[0], "priority": value[1], "action": value[2]}
            for key, value in CATEGORY_META.items()
        },
        "items": rows,
    }


def markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# OCR 草稿复原清单",
        "",
        f"生成日期：{report['generatedOn']}。本清单只描述 OCR 草稿块，不把多题粘连块错误地当成一道题。",
        "",
        "## 总览",
        "",
        f"- 草稿块总数：{summary['totalDraftBlocks']}",
        f"- 已进入正式题库：{summary['alreadyCuratedBlocks']}",
        f"- 尚待复原：{summary['pendingRecoveryBlocks']}",
        "",
        "| 分类 | 优先级 | 数量 | 处理方式 |",
        "| --- | --- | ---: | --- |",
    ]
    for key, meta in report["categories"].items():
        lines.append(
            f"| {meta['label']} | {meta['priority']} | {summary['countsByCategory'].get(key, 0)} | {meta['action']} |"
        )

    lines.extend(["", "## 年份分布", "", "| 年份 | 已完成 | 部分完成 | P0 | 多题粘连 | 缺1项 | 缺2项 | 仅1项 |", "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
    for year, counts in summary["countsByYear"].items():
        lines.append(
            f"| {year} | {counts.get('already_curated', 0)} | {counts.get('partially_recovered', 0)} | {counts.get('complete_single_review', 0)} | "
            f"{counts.get('multi_question_block', 0)} | {counts.get('missing_1_option', 0)} | "
            f"{counts.get('missing_2_options', 0)} | {counts.get('missing_3_options', 0)} |"
        )

    lines.extend(["", "## 待复原明细", ""])
    pending = [item for item in report["items"] if item["category"] != "already_curated"]
    pending.sort(key=lambda item: (item["priority"], item["year"], item["sourcePage"], item["id"]))
    for priority in ("P0", "P1", "P2", "P3"):
        items = [item for item in pending if item["priority"] == priority]
        if not items:
            continue
        lines.extend([f"### {priority}", "", "| 年份 | 页 | 题号 | 已识别选项 | 答案 | 标记 |", "| ---: | ---: | --- | --- | --- | --- |"])
        for item in items:
            flags = "；".join(item["flags"]) or item["categoryLabel"]
            lines.append(
                f"| {item['year']} | {item['sourcePage']} | {item['number']} | "
                f"{''.join(item['optionKeys']) or '-'} | {item['answer'] or '-'} | {flags} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    report = build_report()
    JSON_OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    MARKDOWN_OUTPUT.write_text(markdown(report), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
