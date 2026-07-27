from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS = PROJECT_ROOT / "data" / "overtake-history-drafts.json"
DEFAULT_WORKBOOK = (
    PROJECT_ROOT
    / "tmp"
    / "open-source-research"
    / "overtake"
    / "真题整理"
    / "各年例题分类.xlsx"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "overtake-history-classified.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "data" / "overtake-history-classification-summary.json"
DEFAULT_REPORT = PROJECT_ROOT / "docs" / "overtake-history-classification.md"

CATEGORY_EN = {
    "计算机组成与体系结构": "Computer Organization and Architecture",
    "操作系统": "Operating Systems",
    "数据库系统": "Database Systems",
    "计算机网络": "Computer Networks",
    "系统性能评价": "System Performance Evaluation",
    "开发方法": "Software Development Methods",
    "系统规划": "Systems Planning",
    "系统分析与设计方法": "Systems Analysis and Design",
    "软件架构设计": "Software Architecture Design",
    "设计模式": "Design Patterns",
    "测试评审方法": "Testing and Review",
    "嵌入式系统设计": "Embedded Systems Design",
    "开发管理": "Software Project Management",
    "信息系统基础知识": "Information Systems Fundamentals",
    "基于中间件的开发": "Middleware-based Development",
    "安全性和保密性设计": "Security and Confidentiality Design",
    "系统的可靠性分析与设计": "System Reliability Analysis and Design",
    "软件的知识产权保护": "Software Intellectual Property",
    "标准化知识": "Standardization",
    "应用数学": "Applied Mathematics",
    "虚拟化、云计算与物联网": "Virtualization, Cloud Computing and IoT",
    "专业英语": "Technical English",
}

QUESTION_TYPE_EN = {
    "专业英语填空题": "Technical English Cloze",
    "组合填空题": "Multi-blank Question",
    "图表识读题": "Diagram and Table Interpretation",
    "计算推导题": "Calculation and Derivation",
    "代码与语法题": "Code and Syntax",
    "场景应用题": "Scenario-based Application",
    "概念辨析题": "Concept Distinction",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Classify overtake history questions")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def load_workbook_mapping(path: Path) -> tuple[dict[tuple[int, int], dict[str, Any]], list[dict[str, Any]]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    mapping: dict[tuple[int, int], dict[str, Any]] = {}
    multi_category: list[dict[str, Any]] = []
    for sheet in workbook.worksheets:
        year = int(sheet.title)
        header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = list(header_row)
        for row_index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if not isinstance(row[0], (int, float)):
                continue
            number = int(row[0])
            categories = [
                str(headers[column])
                for column in range(1, min(len(headers), len(row)))
                if headers[column] and row[column] not in (None, "", 0)
            ]
            method = "workbook"
            if not categories:
                categories = ["专业英语"]
                method = "english-tail-fallback"
            if len(categories) > 1:
                multi_category.append(
                    {"year": year, "number": number, "categories": categories}
                )
            mapping[(year, number)] = {
                "categories": categories,
                "method": method,
                "sheet": sheet.title,
                "row": row_index,
            }
    return mapping, multi_category


def media_count(question: dict[str, Any]) -> int:
    media = set(question.get("questionMedia", []))
    media.update(question.get("analysisMedia", []))
    for values in question.get("optionMedia", {}).values():
        media.update(values)
    return len(media)


def detect_question_type(question: dict[str, Any], primary_category: str) -> str:
    stem = str(question.get("stem") or "")
    options = " ".join(str(value or "") for value in question.get("options", {}).values())
    combined = stem + " " + options
    placeholders = set(re.findall(r"[（(]\s*(\d{1,2})\s*[）)]", stem))
    if primary_category == "专业英语":
        return "专业英语填空题"
    if len(placeholders) > 1:
        return "组合填空题"
    if media_count(question) or re.search(r"如图|下图|图中|如下表|表中|图\s*[（(]", stem):
        return "图表识读题"
    calculation_terms = (
        "计算", "求得", "概率", "最少", "最多", "至少", "至多", "平均", "上限", "下限",
        "工期", "关键路径", "吞吐", "响应时间", "时间复杂度", "空间复杂度", "地址", "页号",
        "带宽", "传输时间", "补码", "十六进制", "矩阵", "盈亏", "线性规划", "闭包",
    )
    if primary_category == "应用数学" or any(term in combined for term in calculation_terms):
        return "计算推导题"
    code_terms = (
        "SQL", "SELECT", "UPDATE", "INSERT", "Java", "C++", "XML", "程序段", "伪代码",
        "源程序", "语句", "表达式", "正则", "脚本", "代码",
    )
    if any(term.lower() in combined.lower() for term in code_terms):
        return "代码与语法题"
    scenario_terms = ("某公司", "某企业", "某项目", "某系统", "拟开发", "欲开发", "假设", "现有一个")
    if len(stem) >= 90 and any(term in stem for term in scenario_terms):
        return "场景应用题"
    return "概念辨析题"


def write_report(path: Path, summary: dict[str, Any]) -> None:
    category_rows = ["| 知识领域 | 英文 | 题数 |", "| --- | --- | ---: |"]
    for category, count in summary["categoryCounts"].items():
        category_rows.append(f"| {category} | {CATEGORY_EN.get(category, '')} | {count} |")
    type_rows = ["| 题目形式 | 英文 | 题数 |", "| --- | --- | ---: |"]
    for question_type, count in summary["questionTypeCounts"].items():
        type_rows.append(
            f"| {question_type} | {QUESTION_TYPE_EN.get(question_type, '')} | {count} |"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# 2009-2016 历史题分类报告\n\n"
        f"- 题目总数：{summary['questions']}\n"
        f"- 知识领域：{summary['categoryTotal']} 类\n"
        f"- 题目形式：{summary['questionTypeTotal']} 类\n"
        f"- 分类表直接命中：{summary['workbookClassified']} 道\n"
        f"- 卷尾专业英语补全：{summary['englishFallback']} 道\n"
        f"- 多领域题目：{len(summary['multiCategory'])} 道\n\n"
        "## 知识领域\n\n"
        + "\n".join(category_rows)
        + "\n\n## 题目形式\n\n"
        + "\n".join(type_rows)
        + "\n\n## 说明\n\n"
        "- 知识领域以 `各年例题分类.xlsx` 为主数据源。\n"
        "- 分类表未勾选的题目均为卷尾英文题，统一补为“专业英语”。\n"
        "- 题目形式由题干结构、媒体、关键词和知识领域规则自动判定，适合作为 Anki 标签。\n"
        "- 多领域题保留全部标签，并使用分类表中最靠前的领域作为主分类。\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    mapping, multi_category = load_workbook_mapping(args.workbook)
    if len(questions) != 600:
        raise ValueError(f"expected 600 questions, found {len(questions)}")

    category_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()
    yearly: dict[int, Counter[str]] = defaultdict(Counter)
    methods: Counter[str] = Counter()
    classified: list[dict[str, Any]] = []
    for question in questions:
        number = int(str(question["number"]).split()[1])
        key = (int(question["year"]), number)
        classification = mapping.get(key)
        if not classification:
            raise ValueError(f"missing classification mapping for {key}")
        categories = classification["categories"]
        primary_category = categories[0]
        question_type = detect_question_type(question, primary_category)
        enriched = dict(question)
        enriched["topicHeuristic"] = question.get("topic", "")
        enriched["topic"] = primary_category
        enriched["primaryCategory"] = primary_category
        enriched["categories"] = categories
        enriched["categoryEn"] = CATEGORY_EN.get(primary_category, "")
        enriched["questionType"] = question_type
        enriched["questionTypeEn"] = QUESTION_TYPE_EN[question_type]
        enriched["classification"] = {
            "source": args.workbook.relative_to(PROJECT_ROOT).as_posix(),
            "sheet": classification["sheet"],
            "row": classification["row"],
            "method": classification["method"],
        }
        classified.append(enriched)
        category_counts[primary_category] += 1
        type_counts[question_type] += 1
        yearly[int(question["year"])][primary_category] += 1
        methods[classification["method"]] += 1

    classified.sort(key=lambda item: (item["year"], int(item["number"].split()[1])))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(classified, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {
        "questions": len(classified),
        "categoryTotal": len(category_counts),
        "questionTypeTotal": len(type_counts),
        "workbookClassified": methods["workbook"],
        "englishFallback": methods["english-tail-fallback"],
        "categoryCounts": dict(category_counts.most_common()),
        "questionTypeCounts": dict(type_counts.most_common()),
        "yearlyCategoryCounts": {
            str(year): dict(counts.most_common()) for year, counts in sorted(yearly.items())
        },
        "multiCategory": multi_category,
    }
    args.summary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_report(args.report, summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
