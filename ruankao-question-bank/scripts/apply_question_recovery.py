#!/usr/bin/env python3
"""Apply a reviewed OCR recovery batch to the ready-question seed."""

from __future__ import annotations

import argparse
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED = ROOT / "backend" / "seed" / "questions.json"
DEFAULT_DRAFTS = ROOT / "data" / "questions-draft.json"
DEFAULT_RECOVERY = ROOT / "data" / "question-recovery-batch-1.json"
REQUIRED = {"id", "cloneFromDraft", "number", "topic", "stem", "options", "answer", "analysis", "knowledgeZh", "knowledgeEn"}
BLOCKED = ("\ufffd", "www.", "扫码", "版权所有", "下一题", "浏览器输入网址")


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(items: list[dict[str, Any]], draft_ids: set[str]) -> None:
    ids = [item.get("id") for item in items]
    if not items or len(ids) != len(set(ids)):
        raise ValueError("recovery questions must be non-empty and have unique ids")
    for item in items:
        missing = REQUIRED - item.keys()
        if missing:
            raise ValueError(f"{item.get('id')}: missing fields {sorted(missing)}")
        if item["cloneFromDraft"] not in draft_ids:
            raise ValueError(f"{item['id']}: unknown draft {item['cloneFromDraft']}")
        if set(item["options"]) != set("ABCD") or item["answer"] not in item["options"]:
            raise ValueError(f"{item['id']}: invalid options or answer")
        for field in ("stem", "analysis", "knowledgeZh", "knowledgeEn"):
            text = str(item[field]).strip()
            if not text:
                raise ValueError(f"{item['id']}: empty {field}")
            marker = next((value for value in BLOCKED if value in text), None)
            if marker:
                raise ValueError(f"{item['id']}: {field} contains blocked OCR marker {marker!r}")


def question_number(question: dict[str, Any]) -> int:
    match = re.search(r"\d+", str(question.get("number", "")))
    return int(match.group()) if match else 999


def apply(seed: list[dict[str, Any]], drafts: list[dict[str, Any]], recovery: dict[str, Any]) -> list[dict[str, Any]]:
    draft_by_id = {item["id"]: item for item in drafts}
    items = recovery.get("questions", [])
    validate(items, set(draft_by_id))
    result = {item["id"]: deepcopy(item) for item in seed}
    for patch in items:
        question = deepcopy(draft_by_id[patch["cloneFromDraft"]])
        question.update({key: value for key, value in patch.items() if key != "cloneFromDraft"})
        question["verified"] = True
        question["status"] = "已校验"
        result[question["id"]] = question
    questions = list(result.values())
    questions.sort(key=lambda item: (-int(item["year"]), item.get("season", ""), question_number(item), item["id"]))
    return questions


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED)
    parser.add_argument("--drafts", type=Path, default=DEFAULT_DRAFTS)
    parser.add_argument("--recovery", type=Path, default=DEFAULT_RECOVERY)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    seed = load(args.seed)
    recovered = apply(seed, load(args.drafts), load(args.recovery))
    if not args.check:
        args.seed.write_text(json.dumps(recovered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"input": len(seed), "output": len(recovered), "added": len(recovered) - len(seed), "written": not args.check}, ensure_ascii=False))


if __name__ == "__main__":
    main()
