import json
from pathlib import Path
from typing import Any


def load_sample(seed_path: Path, enrichment_path: Path) -> dict[str, Any]:
    questions = json.loads(seed_path.read_text(encoding="utf-8"))
    enrichment = json.loads(enrichment_path.read_text(encoding="utf-8"))
    question = next(
        (item for item in questions if item.get("id") == enrichment["uid"]),
        None,
    )
    if question is None:
        raise ValueError(f"sample question not found: {enrichment['uid']}")
    if question.get("answer") not in (question.get("options") or {}):
        raise ValueError("sample answer does not match an option")
    return {**question, **enrichment}
