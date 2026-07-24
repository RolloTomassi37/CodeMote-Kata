#!/usr/bin/env python3
"""Audit exported Focus Sheet enrichments before an Anki deck is built."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_ENRICHMENTS = (
    PROJECT_ROOT
    / "output"
    / "anki"
    / "focus-sheet-db"
    / "focus-sheet-db-export.json"
)
DEFAULT_REPORT = DEFAULT_ENRICHMENTS.parent / "enrichment-audit-report.json"
CURRENT_PROMPT_VERSION = 6
CJK_PATTERN = re.compile(r"[\u3400-\u9fff]")
MARKDOWN_PATTERN = re.compile(r"```|`")
NAMED_TERMS = (
    "Spring Security",
    "Spring TestContext",
    "JAAS",
    "JProfiler",
    "VisualVM",
    "JMeter",
    "Gatling",
    "JUnit",
    "TestNG",
    "Testcontainers",
    "Selenium",
    "Cypress",
    "Cucumber",
    "Drools",
    "JADE",
    "Java Agent Development Framework",
    "Java Agent DEvelopment Framework",
    "Jason",
    "Redis",
    "Domain-Driven Design",
    "Critical Chain",
    "Android Activity",
    "Activity/Fragment",
    "Spring Cloud Config",
    "@SpringBootTest",
    "Spring Boot",
    "CyclicBarrier",
    "ZooKeeper",
    "Microsoft Project",
    "MS Project",
    "Jira",
    "Apache Kafka",
    "Kafka",
    "RabbitMQ",
    "Docker",
    "Kubernetes",
    "K8s",
    "ConfigMap",
    "Hibernate",
    "MyBatis",
    "Maven",
    "Gradle",
    "Jenkins",
    "GitHub Actions",
    "Prometheus",
    "Grafana",
    "PostgreSQL",
    "MongoDB",
    "CryptoPolicy",
    "ISO/IEC 25010",
    "AES-NI",
    "AV-Q1",
)
UNANCHORED_FIXES = (
    "引入缓存",
    "使用缓存",
    "通过缓存",
    "缓存优化",
    "异步队列",
    "异步处理",
    "消息队列",
    "use caching",
    "add a cache",
    "cache optimization",
    "asynchronous queue",
    "asynchronous processing",
    "message queue",
)
ADVICE_ANCHORS = {
    "引入缓存": ("缓存", "cache"),
    "使用缓存": ("缓存", "cache"),
    "通过缓存": ("缓存", "cache"),
    "缓存优化": ("缓存", "cache"),
    "use caching": ("缓存", "cache"),
    "add a cache": ("缓存", "cache"),
    "cache optimization": ("缓存", "cache"),
    "异步队列": ("异步", "asynchronous", "消息驱动", "message-driven"),
    "异步处理": ("异步", "asynchronous", "消息驱动", "message-driven"),
    "asynchronous queue": (
        "异步",
        "asynchronous",
        "消息驱动",
        "message-driven",
    ),
    "asynchronous processing": (
        "异步",
        "asynchronous",
        "消息驱动",
        "message-driven",
    ),
    "消息队列": ("消息", "message", "队列", "queue"),
    "message queue": ("消息", "message", "队列", "queue"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--enrichments", type=Path, default=DEFAULT_ENRICHMENTS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="audit a pilot export without requiring every formal question",
    )
    return parser.parse_args()


def load_array(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"{path} must contain a JSON array")
    if not all(isinstance(item, dict) for item in payload):
        raise ValueError(f"{path} contains a non-object item")
    return payload


def flattened_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(flattened_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(flattened_text(item) for item in value)
    return str(value)


def source_material(question: dict[str, Any]) -> str:
    options = question.get("options") or {}
    return " ".join(
        [
            str(question.get("stem", "")),
            str(question.get("analysis", "")),
            str(question.get("knowledgeZh", "")),
            str(question.get("knowledgeEn", "")),
            *[str(value) for value in options.values()],
        ]
    )


def add_issue(
    issues: list[dict[str, str]],
    uid: str,
    code: str,
    detail: str,
) -> None:
    issues.append({"uid": uid, "code": code, "detail": detail})


def audit_item(
    item: dict[str, Any],
    question: dict[str, Any],
    enrichment_dir: Path,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> None:
    uid = str(item.get("uid", "")).strip()
    for key in ("displayTopic", "recallCue", "answerSummary"):
        if len(str(item.get(key, "")).strip()) < 6:
            add_issue(errors, uid, "missing_front_or_summary", key)

    analysis = item.get("codexAnalysisZh")
    if not isinstance(analysis, dict):
        add_issue(errors, uid, "missing_chinese_analysis", "codexAnalysisZh")
    else:
        for key in ("考点定位", "解题思路", "易错点", "延伸知识"):
            if len(str(analysis.get(key, "")).strip()) < 6:
                add_issue(errors, uid, "short_chinese_section", key)
        judgments = analysis.get("逐项判断")
        keys = (
            [str(entry.get("key", "")).strip().upper() for entry in judgments]
            if isinstance(judgments, list)
            and all(isinstance(entry, dict) for entry in judgments)
            else []
        )
        if keys != list("ABCD"):
            add_issue(errors, uid, "invalid_option_judgments", repr(keys))

    notes = item.get("technicalNotesEn")
    if not isinstance(notes, list) or len(notes) != 3:
        add_issue(errors, uid, "invalid_english_sections", "expected exactly 3")
    else:
        for index, note in enumerate(notes, start=1):
            if not isinstance(note, dict):
                add_issue(errors, uid, "invalid_english_section", str(index))
                continue
            text = str(note.get("heading", "")) + " " + str(note.get("body", ""))
            if len(str(note.get("body", "")).strip()) < 40:
                add_issue(errors, uid, "short_english_section", str(index))
            if CJK_PATTERN.search(text):
                add_issue(errors, uid, "chinese_in_english", str(index))

    terms = item.get("englishTerms")
    if not isinstance(terms, list) or not 3 <= len(terms) <= 10:
        add_issue(errors, uid, "invalid_english_terms", "expected 3 to 10")
    elif any(CJK_PATTERN.search(str(term)) for term in terms):
        add_issue(errors, uid, "chinese_in_english_terms", "")

    full_text = flattened_text(item)
    if MARKDOWN_PATTERN.search(full_text):
        add_issue(errors, uid, "markdown_artifact", "backtick or fenced block")

    options = question.get("options") or {}
    answer_text = str(options.get(question.get("answer"), "")).strip()
    for key in ("displayTopic", "recallCue"):
        front_text = str(item.get(key, "")).strip()
        if len(answer_text) >= 2 and answer_text.casefold() in front_text.casefold():
            add_issue(errors, uid, "answer_leak", key)

    meta = str(item.get("analysisMeta", "")).strip()
    generated = meta.lower().startswith("deepseek")
    if generated:
        if f"v{CURRENT_PROMPT_VERSION}" not in meta:
            add_issue(errors, uid, "stale_prompt_version", meta)
        if item.get("references"):
            add_issue(errors, uid, "generated_references", "must be empty")
        material = source_material(question).casefold()
        for name in NAMED_TERMS:
            if name.casefold() not in material and name.casefold() in full_text.casefold():
                add_issue(errors, uid, "unsupported_named_term", name)
        for term in UNANCHORED_FIXES:
            if term.casefold() in full_text.casefold() and not any(
                anchor.casefold() in material
                for anchor in ADVICE_ANCHORS.get(term, (term,))
            ):
                add_issue(errors, uid, "unanchored_implementation_advice", term)

    if not bool(question.get("verified")) and not str(item.get("qualityNote", "")).strip():
        add_issue(errors, uid, "missing_quality_note", "unverified source")

    diagram_path = str(item.get("diagramPath", "")).strip()
    if diagram_path:
        relative = diagram_path.removeprefix("media/").removeprefix("media\\")
        if not (enrichment_dir / "media" / relative).is_file():
            add_issue(errors, uid, "missing_diagram_media", diagram_path)

    if len(str(item.get("answerSummary", "")).strip()) < 12:
        add_issue(warnings, uid, "brief_answer_summary", "under 12 characters")


def main() -> int:
    args = parse_args()
    questions = load_array(args.questions)
    enrichments = load_array(args.enrichments)
    by_id = {str(question.get("id", "")): question for question in questions}
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    ids = [str(item.get("uid", "")).strip() for item in enrichments]
    for uid, count in Counter(ids).items():
        if not uid:
            add_issue(errors, uid, "missing_uid", "")
        elif count > 1:
            add_issue(errors, uid, "duplicate_uid", str(count))

    for item in enrichments:
        uid = str(item.get("uid", "")).strip()
        question = by_id.get(uid)
        if question is None:
            add_issue(errors, uid, "unknown_question", "")
            continue
        audit_item(item, question, args.enrichments.parent, errors, warnings)

    missing = sorted(set(by_id) - set(ids))
    if missing and not args.allow_partial:
        for uid in missing[:100]:
            add_issue(errors, uid, "missing_enrichment", "")
        if len(missing) > 100:
            add_issue(
                errors,
                "*",
                "missing_enrichment_truncated",
                f"{len(missing) - 100} additional questions",
            )

    report = {
        "questions": len(questions),
        "enrichments": len(enrichments),
        "missing": len(missing),
        "errors": len(errors),
        "warnings": len(warnings),
        "errorCounts": dict(sorted(Counter(item["code"] for item in errors).items())),
        "warningCounts": dict(
            sorted(Counter(item["code"] for item in warnings).items())
        ),
        "errorItems": errors,
        "warningItems": warnings,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "questions": report["questions"],
                "enrichments": report["enrichments"],
                "missing": report["missing"],
                "errors": report["errors"],
                "warnings": report["warnings"],
                "report": str(args.report),
            },
            ensure_ascii=False,
        )
    )
    if errors:
        for item in errors[:20]:
            print(
                f"ERROR {item['uid']} {item['code']}: {item['detail']}",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
