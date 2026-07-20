from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_ROOT / "data"
OCR_ROOT = DATA_ROOT / "ocr-windows"
TEXT_ROOT = DATA_ROOT / "text"
WEB_DATA = PROJECT_ROOT / "web" / "questions-preview.js"

MARKETING_PATTERNS = (
    "软考达人",
    "ruankaodaren.com",
    "淘宝搜索",
    "浏览器输入网址",
    "文老师软考",
)


def clean_lines(text: str) -> list[str]:
    lines = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if any(pattern in line for pattern in MARKETING_PATTERNS):
            continue
        if re.fullmatch(r"第?\d+页(?:共\d+页)?", line):
            continue
        lines.append(line)
    return lines


def load_pages(source_id: str) -> list[dict[str, Any]]:
    pages = []
    for page_file in sorted((OCR_ROOT / source_id).glob("page-*.json")):
        pages.append(json.loads(page_file.read_text(encoding="utf-8")))
    return pages


def write_text_corpus(source: dict[str, Any], pages: list[dict[str, Any]]) -> dict[str, Any]:
    sections = [
        f"来源文件：{source['file_name']}",
        f"来源类型：{source['source_label']}",
        f"年份：{source['year']} {source['season']}",
        f"科目：{source['subject']}",
        f"Source ID：{source['source_id']}",
        "",
    ]
    character_count = 0
    line_count = 0
    for page in pages:
        cleaned = clean_lines(page["plain_text"])
        page_text = "\n".join(cleaned)
        character_count += len(page_text)
        line_count += len(cleaned)
        sections.extend([f"===== PAGE {page['page_number']:04d} =====", page_text, ""])

    TEXT_ROOT.mkdir(parents=True, exist_ok=True)
    output_file = TEXT_ROOT / f"{source['source_id']}.txt"
    output_file.write_text("\n".join(sections), encoding="utf-8-sig")
    return {
        "source_id": source["source_id"],
        "file_name": source["file_name"],
        "page_count": len(pages),
        "character_count": character_count,
        "line_count": line_count,
        "text_file": str(output_file.relative_to(PROJECT_ROOT)).replace("\\", "/"),
    }


def topic_for(text: str) -> str:
    topics = (
        (("曼彻斯特", "编码", "网络"), "计算机网络"),
        (("进程", "死锁", "银行家", "文件", "磁盘"), "操作系统"),
        (("关系模式", "数据库", "SQL", "范式", "E-R"), "数据库"),
        (("UML", "用例图", "类图", "组件图", "部署图"), "UML与建模"),
        (("设计模式", "解释器", "观察者", "工厂"), "设计模式"),
        (("架构", "质量属性", "ATAM", "ABSD"), "软件架构"),
        (("项目", "工期", "关键路径", "最晚开始"), "项目管理"),
        (("加密", "安全", "攻击", "认证"), "信息安全"),
    )
    for keywords, topic in topics:
        if any(keyword.lower() in text.lower() for keyword in keywords):
            return topic
    return "待分类"


def parse_page_questions(source: dict[str, Any], page: dict[str, Any]) -> list[dict[str, Any]]:
    lines = clean_lines(page["plain_text"])
    text = "\n".join(lines)
    question_pattern = re.compile(r"(?m)^(\d{1,2}(?:[-&]\d{1,2})?)[．.、](?=\S)")
    starts = list(question_pattern.finditer(text))
    drafts = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        block = text[match.start():end].strip()
        answer_match = re.search(r"(?:【?答案】?|正确答案)[：:]?\s*([A-Da-d]{1,8})", block)
        if not answer_match:
            continue

        question_part = block[: answer_match.start()].strip()
        analysis_match = re.search(r"(?:解析|解沂|解折)[：:.．]?\s*(.*)", block[answer_match.end():], re.S)
        analysis = analysis_match.group(1).strip() if analysis_match else "原资料未识别出完整解析。"
        option_pattern = re.compile(r"(?<![A-Za-z])([A-Da-d])[.．、](?=\S)")
        option_matches = list(option_pattern.finditer(question_part))
        options: dict[str, str] = {}
        first_option_start = None
        for option_index, option_match in enumerate(option_matches):
            key = option_match.group(1).upper()
            if key in options:
                continue
            option_end = (
                option_matches[option_index + 1].start()
                if option_index + 1 < len(option_matches)
                else len(question_part)
            )
            value = question_part[option_match.end():option_end].strip().replace("\n", " ")
            options[key] = value
            if first_option_start is None:
                first_option_start = option_match.start()

        if first_option_start is None:
            continue
        stem = question_part[match.end() - match.start():first_option_start].strip().replace("\n", "")
        answer = answer_match.group(1).upper()
        complete_options = all(key in options and options[key] for key in "ABCD")
        status = "待校验" if complete_options and all(key in "ABCD" for key in answer) else "结构不完整"
        drafts.append(
            {
                "id": f"{source['source_id']}-p{page['page_number']:04d}-q{match.group(1)}",
                "year": source["year"],
                "season": source["season"],
                "subject": "综合知识",
                "number": f"第 {match.group(1)} 题",
                "topic": topic_for(stem + analysis),
                "isRecall": source["is_recall"],
                "verified": False,
                "status": status,
                "stem": stem,
                "options": options,
                "answer": answer,
                "analysis": analysis.replace("\n", ""),
                "source": f"{source['file_name']}，第 {page['page_number']} 页",
                "sourceId": source["source_id"],
                "sourcePage": page["page_number"],
                "rawBlock": block,
            }
        )
    return drafts


def main() -> None:
    sources = json.loads((DATA_ROOT / "sources.json").read_text(encoding="utf-8"))
    canonical = [source for source in sources if source["canonical"]]
    text_index = []
    drafts = []
    for source in canonical:
        pages = load_pages(source["source_id"])
        text_index.append(write_text_corpus(source, pages))
        for page in pages:
            drafts.extend(parse_page_questions(source, page))

    draft_output = DATA_ROOT / "questions-draft.json"
    draft_output.write_text(json.dumps(drafts, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_ROOT / "text-index.json").write_text(
        json.dumps(text_index, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    preview = [
        item
        for item in drafts
        if item["status"] == "待校验"
        and len(item["answer"]) == 1
        and 8 <= len(item["stem"]) <= 700
        and all(0 < len(item["options"][key]) <= 500 for key in "ABCD")
    ]
    preview.sort(
        key=lambda item: (-item["year"], item["season"] != "上半年", item["sourcePage"], item["number"])
    )
    WEB_DATA.write_text(
        "window.RUANKAO_QUESTIONS = "
        + json.dumps(preview, ensure_ascii=False, indent=2)
        + ";\n",
        encoding="utf-8",
    )
    summary = {
        "canonical_sources": len(canonical),
        "text_pages": sum(item["page_count"] for item in text_index),
        "text_characters": sum(item["character_count"] for item in text_index),
        "draft_questions": len(drafts),
        "preview_questions": len(preview),
        "recall_preview_questions": sum(item["isRecall"] for item in preview),
    }
    (DATA_ROOT / "build-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
