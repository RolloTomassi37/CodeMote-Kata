"""Build the standalone one-card Focus Sheet Anki sample."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_DEPS = PROJECT_ROOT / "output" / "anki" / ".deps"
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))

import genanki  # noqa: E402

from focus_sheet_template import (  # noqa: E402
    BACK_TEMPLATE,
    CARD_CSS,
    FIELD_NAMES,
    FRONT_TEMPLATE,
    build_fields,
    render_preview,
)


MODEL_ID = 2307202601
DECK_ID = 2307202602
MODEL_NAME = "Codemote-Kata · Focus Sheet v1"
DECK_NAME = "软考高级::系统架构设计师::Focus Sheet 样例"
APKG_NAME = "Codemote-Kata_系统架构设计师_Focus-Sheet_曼彻斯特样例.apkg"
PREVIEW_NAME = "Focus-Sheet-曼彻斯特样例预览.html"
DEFAULT_SEED = PROJECT_ROOT / "backend" / "seed" / "questions.json"
DEFAULT_ENRICHMENT = PROJECT_ROOT / "data" / "anki" / "focus-sheet-manchester.json"
DEFAULT_DIAGRAM = PROJECT_ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "anki" / "focus-sheet-sample"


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


def stable_guid(uid: str) -> str:
    digest = hashlib.sha256(f"focus-sheet-v1:{uid}".encode("utf-8")).hexdigest()
    return digest[:20]


def make_model() -> genanki.Model:
    return genanki.Model(
        MODEL_ID,
        MODEL_NAME,
        fields=[{"name": field} for field in FIELD_NAMES],
        templates=[
            {
                "name": "Focus Sheet",
                "qfmt": FRONT_TEMPLATE,
                "afmt": BACK_TEMPLATE,
            }
        ],
        css=CARD_CSS,
        sort_field_index=0,
    )


def write_preview(output_dir: Path, fields: dict[str, str]) -> Path:
    preview = output_dir / PREVIEW_NAME
    front = render_preview(FRONT_TEMPLATE, fields)
    back = render_preview(BACK_TEMPLATE, fields)
    preview.write_text(
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Codemote-kata · Focus Sheet 预览</title>"
        f"<style>{CARD_CSS}</style>"
        "<style>body{margin:0}.preview-label{max-width:760px;margin:18px auto 8px;"
        "padding:0 12px;font:700 13px sans-serif}</style>"
        "</head><body class=\"card\">"
        "<div class=\"preview-label\">Front</div>"
        f"{front}<div class=\"preview-label\">Back</div>{back}</body></html>\n",
        encoding="utf-8",
    )
    return preview


def build_sample(
    seed_path: Path,
    enrichment_path: Path,
    diagram_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Build one enriched Focus Sheet note and return its artifact manifest."""
    sample = load_sample(seed_path, enrichment_path)
    if not diagram_path.is_file():
        raise FileNotFoundError(diagram_path)

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    diagram = output_dir / diagram_path.name
    shutil.copy2(diagram_path, diagram)

    fields = build_fields(sample, diagram.name)
    if tuple(fields) != FIELD_NAMES:
        raise ValueError("Focus Sheet fields do not match the model definition")
    uid = str(sample["id"])
    note = genanki.Note(
        model=make_model(),
        fields=[fields[field] for field in FIELD_NAMES],
        guid=stable_guid(uid),
        tags=["focus-sheet", "sample", "manchester"],
    )
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    deck.add_note(note)

    apkg = output_dir / APKG_NAME
    package = genanki.Package(deck)
    package.media_files = [str(diagram)]
    package.write_to_file(str(apkg))
    preview = write_preview(output_dir, fields)

    manifest = {
        "apkg": str(apkg.resolve()),
        "preview": str(preview.resolve()),
        "diagram": str(diagram.resolve()),
        "noteCount": 1,
        "cardCount": 1,
        "mediaCount": 1,
        "fieldCount": len(FIELD_NAMES),
        "uid": uid,
        "modelName": MODEL_NAME,
        "deckName": DECK_NAME,
    }
    manifest_path = output_dir / "build-manifest.json"
    manifest["manifest"] = str(manifest_path.resolve())
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    manifest = build_sample(
        DEFAULT_SEED,
        DEFAULT_ENRICHMENT,
        DEFAULT_DIAGRAM,
        DEFAULT_OUTPUT_DIR,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
