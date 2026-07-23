"""Validate the standalone Focus Sheet APKG at the collection level."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

from build_focus_sheet_sample import DEFAULT_OUTPUT_DIR, MODEL_NAME
from focus_sheet_template import FIELD_NAMES


DEFAULT_APKG = DEFAULT_OUTPUT_DIR / "Codemote-Kata_系统架构设计师_Focus-Sheet_曼彻斯特样例.apkg"
EXPECTED_DIAGRAM = "_codemote_manchester.svg"


class ImageSourceParser(HTMLParser):
    """Collect exact src attributes from img elements in a field fragment."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sources: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag != "img":
            return
        for name, value in attrs:
            if name == "src" and value is not None:
                self.sources.append(value)


def image_sources(fragment: str) -> list[str]:
    parser = ImageSourceParser()
    parser.feed(fragment)
    parser.close()
    return parser.sources


def sqlite_temp_dir() -> str | None:
    """Use an ASCII temp path where the Windows SQLite build needs one."""
    if os.name != "nt":
        return None
    windows_temp = Path(os.environ.get("SystemDrive", "C:") + "/") / "Temp"
    windows_temp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=windows_temp):
        pass
    return str(windows_temp)


def validate_apkg(apkg: Path) -> dict[str, object]:
    errors: list[str] = []
    note_count = 0
    card_count = 0
    media_map: dict[str, str] = {}
    fields: list[dict[str, object]] = []
    note_fields: list[str] = []

    try:
        with zipfile.ZipFile(apkg) as archive:
            names = set(archive.namelist())
            collection_name = next(
                (name for name in ("collection.anki2", "collection.anki21") if name in names),
                None,
            )
            if collection_name is None:
                raise ValueError("APKG does not contain an Anki collection")
            if "media" not in names:
                raise ValueError("APKG does not contain a media map")
            parsed_media_map = json.loads(archive.read("media"))
            if not isinstance(parsed_media_map, dict):
                raise ValueError("APKG media map is not an object")
            media_map = {
                str(member): str(filename)
                for member, filename in parsed_media_map.items()
            }
            for member in media_map:
                if member not in names:
                    errors.append(
                        f"media map key is missing archive payload: {member}"
                    )
            with tempfile.TemporaryDirectory(dir=sqlite_temp_dir()) as temporary:
                database = Path(temporary) / collection_name
                database.write_bytes(archive.read(collection_name))
                connection = sqlite3.connect(str(database))
                try:
                    note_count = connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
                    card_count = connection.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
                    models_json = connection.execute("SELECT models FROM col").fetchone()[0]
                    note_fields = [
                        row[0] for row in connection.execute("SELECT flds FROM notes")
                    ]
                finally:
                    connection.close()
            models = json.loads(models_json)
            model = next(
                (value for value in models.values() if value.get("name") == MODEL_NAME),
                None,
            )
            if model is None:
                errors.append(f"model not found: {MODEL_NAME}")
            else:
                fields = model.get("flds", [])
    except (OSError, ValueError, zipfile.BadZipFile, sqlite3.Error, json.JSONDecodeError) as error:
        errors.append(str(error))

    if note_count != 1:
        errors.append(f"expected 1 note, found {note_count}")
    if card_count != 1:
        errors.append(f"expected 1 card, found {card_count}")
    if EXPECTED_DIAGRAM not in media_map.values():
        errors.append(f"missing {EXPECTED_DIAGRAM} in media map")
    if len(fields) != len(FIELD_NAMES):
        errors.append(f"expected {len(FIELD_NAMES)} fields, found {len(fields)}")
    field_names = [field.get("name") for field in fields]
    if field_names != list(FIELD_NAMES):
        errors.append("model field order does not match FIELD_NAMES")
    if "CodexAnalysisZh" not in field_names:
        errors.append("missing CodexAnalysisZh field")
    if "DiagramMedia" in field_names:
        diagram_index = field_names.index("DiagramMedia")
        for note_number, packed_fields in enumerate(note_fields, start=1):
            values = packed_fields.split("\x1f")
            sources = (
                image_sources(values[diagram_index])
                if diagram_index < len(values)
                else []
            )
            exact_mapped_sources = set(sources).intersection(media_map.values())
            if EXPECTED_DIAGRAM not in exact_mapped_sources:
                errors.append(
                    f"DiagramMedia field in note {note_number} must contain an "
                    "<img> whose src exactly matches mapped media filename "
                    f"{EXPECTED_DIAGRAM}"
                )

    return {
        "valid": not errors,
        "notes": note_count,
        "cards": card_count,
        "media": len(media_map),
        "fields": len(fields),
        "apkg": str(apkg.resolve()),
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the Focus Sheet sample APKG")
    parser.add_argument("--apkg", type=Path, default=DEFAULT_APKG)
    args = parser.parse_args()
    result = validate_apkg(args.apkg)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
