#!/usr/bin/env python3
import argparse
import copy
import json
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_CANDIDATES = PROJECT_ROOT / "data" / "overtake-history-classified.json"
DEFAULT_READY = PROJECT_ROOT / "data" / "overtake-history-ready.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "data" / "overtake-history-promotion-summary.json"
MEDIA_REQUIRED_STATUSES = {"历史候选-含图待校验", "历史候选-选项为图片"}
READY_FIELDS = (
    "id", "year", "season", "subject", "number", "topic", "isRecall", "verified",
    "status", "stem", "options", "answer", "analysis", "knowledgeZh", "knowledgeEn",
    "source", "sourceId", "sourcePage", "rawBlock",
)


def is_publishable(question):
    if question.get("status") in MEDIA_REQUIRED_STATUSES:
        return False
    if not str(question.get("stem", "")).strip() or not str(question.get("analysis", "")).strip():
        return False
    if question.get("answer") not in {"A", "B", "C", "D"}:
        return False
    options = question.get("options") or {}
    return all(str(options.get(key, "")).strip() for key in "ABCD")


def to_ready_question(question):
    value = copy.deepcopy(question)
    value["topic"] = value.get("primaryCategory") or value.get("topic") or "综合知识"
    value["verified"] = False
    value["status"] = "历史真题-待校验"
    value.setdefault("knowledgeZh", "")
    value.setdefault("knowledgeEn", "")
    return {field: value.get(field, "") for field in READY_FIELDS}


def promote_candidates(base, candidates):
    promoted = [to_ready_question(item) for item in candidates if is_publishable(item)]
    excluded = Counter()
    for item in candidates:
        if is_publishable(item):
            continue
        reason = "requires_media" if item.get("status") in MEDIA_REQUIRED_STATUSES else "incomplete"
        excluded[reason] += 1

    promoted.sort(key=lambda item: (item["year"], item["number"], item["id"]))
    candidate_ids = {item["id"] for item in candidates}
    merged = [copy.deepcopy(item) for item in base if item["id"] not in candidate_ids]
    merged.extend(promoted)
    merged.sort(key=lambda item: (-int(item["year"]), item["id"]))
    return merged, promoted, dict(sorted(excluded.items()))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description="Publish text-complete 2009-2016 history questions")
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
    parser.add_argument("--ready-output", type=Path, default=DEFAULT_READY)
    parser.add_argument("--summary-output", type=Path, default=DEFAULT_SUMMARY)
    args = parser.parse_args()

    base = json.loads(args.base.read_text(encoding="utf-8"))
    candidates = json.loads(args.candidates.read_text(encoding="utf-8"))
    merged, promoted, excluded = promote_candidates(base, candidates)
    by_year = Counter(str(item["year"]) for item in promoted)
    summary = {
        "readyBefore": len([item for item in base if not item["id"].startswith("overtake-")]),
        "promoted": len(promoted),
        "readyAfter": len(merged),
        "perYear": dict(sorted(by_year.items())),
        "excluded": excluded,
        "policy": "Publish complete text questions; keep image-dependent questions in the draft layer.",
    }
    write_json(args.base, merged)
    write_json(args.ready_output, promoted)
    write_json(args.summary_output, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
