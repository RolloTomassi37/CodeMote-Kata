from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_ROOT / "data"
EXPECTED_YEARS = range(2009, 2017)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def media_paths(question: dict[str, Any]) -> set[str]:
    values = set(question.get("questionMedia", []))
    values.update(question.get("analysisMedia", []))
    for paths in question.get("optionMedia", {}).values():
        values.update(paths)
    return values


def main() -> None:
    candidates = load_json(DATA_ROOT / "overtake-history-drafts.json")
    sources = load_json(DATA_ROOT / "overtake-history-sources.json")
    summary = load_json(DATA_ROOT / "overtake-history-summary.json")
    ready = load_json(PROJECT_ROOT / "backend" / "seed" / "questions.json")
    published = load_json(DATA_ROOT / "overtake-history-ready.json")

    errors: list[str] = []
    if len(candidates) != 600:
        errors.append(f"expected 600 candidates, found {len(candidates)}")
    if len(sources) != 8:
        errors.append(f"expected 8 sources, found {len(sources)}")
    ids = [item["id"] for item in candidates]
    if len(ids) != len(set(ids)):
        errors.append("candidate IDs are not unique")

    ready_ids = {item["id"] for item in ready}
    history_in_ready = {item_id for item_id in ready_ids if item_id.startswith("overtake-")}
    published_ids = {item["id"] for item in published}
    unexpected_published = sorted(history_in_ready - published_ids)
    missing_published = sorted(published_ids - history_in_ready)
    if unexpected_published:
        errors.append(f"unapproved history questions in ready seed: {unexpected_published[:5]}")
    if missing_published:
        errors.append(f"approved history questions missing from ready seed: {missing_published[:5]}")

    source_ids = {item["source_id"] for item in sources}
    revisions = {item["source_revision"] for item in sources}
    if revisions != {summary["sourceRevision"]}:
        errors.append(f"source revision mismatch: {sorted(revisions)}")
    if not re.fullmatch(r"[0-9a-f]{40}", summary["sourceRevision"]):
        errors.append(f"invalid source revision: {summary['sourceRevision']}")

    referenced_media: set[str] = set()
    per_year: dict[int, int] = {}
    for year in EXPECTED_YEARS:
        annual = [item for item in candidates if item["year"] == year]
        per_year[year] = len(annual)
        numbers = sorted(int(item["number"].split()[1]) for item in annual)
        if numbers != list(range(1, 76)):
            errors.append(f"{year}: question numbers are not exactly 1-75")

    for question in candidates:
        question_id = question["id"]
        if question["sourceId"] not in source_ids:
            errors.append(f"{question_id}: unknown source {question['sourceId']}")
        if not question.get("stem"):
            errors.append(f"{question_id}: empty stem")
        if not question.get("analysis"):
            errors.append(f"{question_id}: empty analysis")
        if question.get("answer") not in "ABCD" or len(question.get("answer", "")) != 1:
            errors.append(f"{question_id}: invalid answer {question.get('answer')!r}")
        if set(question.get("options", {})) != set("ABCD"):
            errors.append(f"{question_id}: options do not contain exactly A-D")
            continue
        option_media = question.get("optionMedia", {})
        for key in "ABCD":
            if not question["options"][key] and not option_media.get(key):
                errors.append(f"{question_id}: option {key} has neither text nor media")
        if question.get("duplicateOf") and question["duplicateOf"] not in ready_ids:
            errors.append(f"{question_id}: duplicateOf target does not exist")
        for relative_path in media_paths(question):
            referenced_media.add(relative_path)
            target = PROJECT_ROOT / relative_path
            if not target.is_file() or target.stat().st_size == 0:
                errors.append(f"{question_id}: missing media {relative_path}")

    actual_media = {
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in (DATA_ROOT / "overtake-history-media").rglob("*")
        if path.is_file()
    }
    unreferenced_media = sorted(actual_media - referenced_media)
    if unreferenced_media:
        errors.append(f"unreferenced media files: {unreferenced_media[:5]}")
    result = {
        "valid": not errors,
        "sources": len(sources),
        "candidates": len(candidates),
        "perYear": per_year,
        "publishedHistoryQuestions": len(history_in_ready),
        "publishedSetMatches": history_in_ready == published_ids,
        "sourceRevision": summary["sourceRevision"],
        "mediaFiles": len(actual_media),
        "referencedMediaFiles": len(referenced_media),
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
