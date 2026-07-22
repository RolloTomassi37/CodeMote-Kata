#!/usr/bin/env python3
"""Apply the reviewed question corrections to the ready-question seed."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_CURATION = PROJECT_ROOT / "data" / "question-curation-v1.json"
REQUIRED_FIELDS = {
    "id",
    "topic",
    "stem",
    "options",
    "answer",
    "analysis",
    "knowledgeZh",
    "knowledgeEn",
}
BLOCKED_TEXT_MARKERS = ("\ufffd", "www.", "扫码", "版权所有", "下一题")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_curation(curation: dict[str, Any]) -> None:
    questions = curation.get("questions", [])
    ids = [item.get("id") for item in questions]
    if not questions or len(ids) != len(set(ids)):
        raise ValueError("curation questions must be non-empty and have unique ids")

    for item in questions:
        missing = REQUIRED_FIELDS - item.keys()
        if missing:
            raise ValueError(f"{item.get('id')}: missing fields {sorted(missing)}")
        if set(item["options"]) != set("ABCD"):
            raise ValueError(f"{item['id']}: options must contain A, B, C and D")
        if item["answer"] not in item["options"]:
            raise ValueError(f"{item['id']}: answer does not match an option")
        for field in ("stem", "analysis", "knowledgeZh", "knowledgeEn"):
            if not str(item[field]).strip():
                raise ValueError(f"{item['id']}: {field} must not be empty")
            marker = next((value for value in BLOCKED_TEXT_MARKERS if value in str(item[field])), None)
            if marker:
                raise ValueError(f"{item['id']}: {field} contains blocked OCR marker {marker!r}")


def apply_curation(seed: list[dict[str, Any]], curation: dict[str, Any]) -> list[dict[str, Any]]:
    validate_curation(curation)
    originals = {question["id"]: question for question in seed}
    remove_ids = set(curation.get("removeIds", []))
    patches = curation["questions"]
    patch_by_id: dict[str, dict[str, Any]] = {}
    clones_by_source: dict[str, list[dict[str, Any]]] = {}

    for item in patches:
        source_id = item.get("cloneFrom")
        if item["id"] in originals:
            patch_by_id[item["id"]] = item
        elif source_id and source_id in originals:
            clones_by_source.setdefault(source_id, []).append(item)
        else:
            raise ValueError(f"{item['id']}: neither the question nor its clone source is in the seed")

    curated: list[dict[str, Any]] = []
    for original in seed:
        original_id = original["id"]
        replacements = clones_by_source.get(original_id, [])
        if replacements:
            for patch in replacements:
                question = deepcopy(original)
                question.update({key: value for key, value in patch.items() if key != "cloneFrom"})
                question["verified"] = True
                question["status"] = "已校验"
                curated.append(question)
            continue
        if original_id in remove_ids:
            continue

        if original_id not in patch_by_id:
            curated.append(deepcopy(original))
            continue

        question = deepcopy(original)
        question.update({key: value for key, value in patch_by_id[original_id].items() if key != "cloneFrom"})
        question["verified"] = True
        question["status"] = "已校验"
        curated.append(question)

    expected_count = len(seed) - len(remove_ids & set(originals)) + sum(len(items) for items in clones_by_source.values())
    if len(curated) != expected_count:
        raise ValueError(f"expected {expected_count} curated questions, got {len(curated)}")
    return curated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED)
    parser.add_argument("--curation", type=Path, default=DEFAULT_CURATION)
    parser.add_argument("--check", action="store_true", help="validate without writing the seed")
    args = parser.parse_args()

    seed = read_json(args.seed)
    curation = read_json(args.curation)
    curated = apply_curation(seed, curation)
    if not args.check:
        args.seed.write_text(
            json.dumps(curated, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        json.dumps(
            {
                "input": len(seed),
                "output": len(curated),
                "verified": sum(bool(item["verified"]) for item in curated),
                "bilingual": sum(bool(item["knowledgeZh"] and item["knowledgeEn"]) for item in curated),
                "written": not args.check,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
