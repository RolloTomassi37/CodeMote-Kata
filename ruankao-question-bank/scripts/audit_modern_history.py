"""Audit recovery readiness for 2017-2026 system architect questions."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
HIRES_OCR = DATA / "ocr-windows-hires"
RAPID_OCR = DATA / "ocr"
WINDOWS_OCR = DATA / "ocr-windows"
OUTPUT_JSON = DATA / "modern-history-recovery-summary.json"
OUTPUT_DOC = ROOT / "docs" / "2017-2026-recovery-plan.md"


YEAR_STRATEGY: dict[int, dict[str, str]] = {
    2017: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "继续为依赖原图的题接入本地媒体，并逐题复核解析。",
    },
    2018: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "继续为依赖原图的题接入本地媒体，并逐题复核解析。",
    },
    2019: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "补齐图表题媒体，继续用本地解析卷扩充逐题解析。",
    },
    2020: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "补齐图表题媒体，并复核剩余结构不完整题。",
    },
    2021: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "优先复原图表题，并继续清理既有 OCR 草稿。",
    },
    2022: {
        "sourceLevel": "官方完整资料",
        "stage": "文字题已恢复",
        "action": "补齐图表题媒体，并用独立答案解析卷继续增强解析。",
    },
    2023: {
        "sourceLevel": "考后还原题",
        "stage": "部分已恢复",
        "action": "保留回忆题标记，补齐缺选项并拆分多空题，不冒充官方原卷。",
    },
    2024: {
        "sourceLevel": "考点回忆为主",
        "stage": "原始题面不完整",
        "action": "完整题进入回忆题层；只有考点、答案或残缺选项的内容进入知识点层。",
    },
    2025: {
        "sourceLevel": "考后回忆题",
        "stage": "部分已恢复",
        "action": "优先校订题干和四个选项齐全的题，其余保留在人工复原队列。",
    },
    2026: {
        "sourceLevel": "公开回忆资料",
        "stage": "待归档到本地",
        "action": "归档已发现的公开回忆页，核验题干完整度后再进入回忆题层。",
    },
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def count_pages(root: Path, source_ids: set[str]) -> tuple[int, list[str]]:
    used: list[str] = []
    pages = 0
    if not root.is_dir():
        return pages, used
    for source_id in sorted(source_ids):
        directory = root / source_id
        count = sum(1 for _ in directory.glob("page-*.json"))
        if count:
            pages += count
            used.append(source_id)
    return pages, used


def main() -> None:
    sources = load_json(DATA / "sources.json")
    drafts = load_json(DATA / "questions-draft.json")
    ready = load_json(ROOT / "backend" / "seed" / "questions.json")

    pdf_counts = Counter(item.get("year") for item in sources)
    draft_counts = Counter(item.get("year") for item in drafts)
    ready_counts = Counter(item.get("year") for item in ready)
    by_year: list[dict[str, Any]] = []

    for year in range(2017, 2027):
        year_sources = [item for item in sources if item.get("year") == year]
        source_ids = {item["source_id"] for item in year_sources}
        hires_pages, hires_sources = count_pages(HIRES_OCR, source_ids)
        rapid_pages, rapid_sources = count_pages(RAPID_OCR, source_ids)
        windows_pages, windows_sources = count_pages(WINDOWS_OCR, source_ids)
        strategy = YEAR_STRATEGY[year]
        by_year.append(
            {
                "year": year,
                "pdfFiles": pdf_counts[year],
                "sourceFiles": [item["file_name"] for item in year_sources],
                "hiresOcrPages": hires_pages,
                "hiresOcrSources": hires_sources,
                "rapidOcrPages": rapid_pages,
                "rapidOcrSources": rapid_sources,
                "legacyWindowsOcrPages": windows_pages,
                "legacyWindowsOcrSources": windows_sources,
                "drafts": draft_counts[year],
                "ready": ready_counts[year],
                **strategy,
            }
        )

    report = {
        "generatedOn": date.today().isoformat(),
        "scope": "2017-2026 系统架构设计师题库",
        "summary": {
            "pdfFiles": sum(item["pdfFiles"] for item in by_year),
            "hiresOcrPages": sum(item["hiresOcrPages"] for item in by_year),
            "drafts": sum(item["drafts"] for item in by_year),
            "ready": sum(item["ready"] for item in by_year),
            "yearsWithLocalSources": [item["year"] for item in by_year if item["pdfFiles"]],
            "yearsWithoutLocalSources": [item["year"] for item in by_year if not item["pdfFiles"]],
        },
        "years": by_year,
    }
    OUTPUT_JSON.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# 2017-2026 题库恢复计划",
        "",
        f"生成日期：{report['generatedOn']}。本报告区分 OCR 完成、切题完成和题源本身完整三件事。",
        "",
        "## 结论",
        "",
        "- 2017-2025 的本地 PDF 均已登记；2026 暂无本地 PDF，但已发现可供核验的公开回忆页。",
        "- 旧流程并非卡在没有 OCR，而是使用了较低分辨率文本，并且解析器只支持少数题号格式。",
        "- 现已为选择题相关资料补做 3x Windows OCR；完整题目仍需经过切题、答案关联和人工校订后才能进入正式题库。",
        "- 2024 回忆资料存在只有考点、没有完整题干或四个选项的内容，这是题源不完整，不是单纯 OCR 失败。",
        "",
        "## 逐年状态",
        "",
        "| 年份 | PDF | 3x OCR 页 | 旧草稿 | 正式题 | 题源级别 | 当前阶段 | 下一步 |",
        "|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for item in by_year:
        lines.append(
            f"| {item['year']} | {item['pdfFiles']} | {item['hiresOcrPages']} | "
            f"{item['drafts']} | {item['ready']} | {item['sourceLevel']} | "
            f"{item['stage']} | {item['action']} |"
        )
    lines.extend(
        [
            "",
            "## 恢复顺序",
            "",
            "1. **P0：2017-2022 官方资料。** 文字完整题已进入正式题库；下一步接入图表媒体并扩充逐题解析。",
            "2. **P1：2023、2025 回忆题。** 校订已经具备完整题干、A-D 选项和答案的内容，其余继续保留回忆题状态。",
            "3. **P2：2024 回忆考点。** 将完整题和知识点回忆分层保存，禁止根据考点擅自补造成所谓原题。",
            "4. **P3：2026。** 已发现公开回忆页，但当前没有本地 PDF；先归档和交叉核验，不虚构或空占位。",
            "",
            "## OCR 策略",
            "",
            "- 主文本：3x Windows OCR，用于快速覆盖全部页面。",
            "- 二次识别：只对缺题号、缺选项或公式乱码页面调用 RapidOCR。",
            "- 图表题：保留原页或题目区域图片，文字无法可靠表达的选项不强制转写。",
            "- 入库门槛：题干、A-D 选项、答案、来源页齐全；回忆题必须保留 `isRecall` 标记。",
            "",
        ]
    )
    OUTPUT_DOC.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
