"""Validate the complete Focus Sheet APKG against its build manifest."""

from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from build_focus_sheet_deck import (
    APKG_NAME,
    DEFAULT_OUTPUT_DIR,
    MANIFEST_NAME,
)
from focus_sheet_template import FIELD_NAMES
from validate_focus_sheet_sample import image_sources, sqlite_temp_dir


DEFAULT_APKG = DEFAULT_OUTPUT_DIR / APKG_NAME
DEFAULT_MANIFEST = DEFAULT_OUTPUT_DIR / MANIFEST_NAME


def load_collection(
    apkg: Path,
) -> tuple[
    set[str],
    dict[str, str],
    dict[str, Any],
    dict[str, Any],
    list[tuple[str, str]],
    int,
]:
    with zipfile.ZipFile(apkg) as archive:
        names = set(archive.namelist())
        collection_name = next(
            (
                name
                for name in ("collection.anki2", "collection.anki21")
                if name in names
            ),
            None,
        )
        if collection_name is None:
            raise ValueError("APKG does not contain an Anki collection")
        if "media" not in names:
            raise ValueError("APKG does not contain a media map")
        media_payload = json.loads(archive.read("media"))
        if not isinstance(media_payload, dict):
            raise ValueError("APKG media map is not an object")
        media_map = {
            str(member): str(filename)
            for member, filename in media_payload.items()
        }
        with tempfile.TemporaryDirectory(dir=sqlite_temp_dir()) as temporary:
            database = Path(temporary) / collection_name
            database.write_bytes(archive.read(collection_name))
            connection = sqlite3.connect(str(database))
            try:
                models = json.loads(
                    connection.execute("SELECT models FROM col").fetchone()[0]
                )
                decks = json.loads(
                    connection.execute("SELECT decks FROM col").fetchone()[0]
                )
                notes = list(connection.execute("SELECT guid, flds FROM notes"))
                card_count = connection.execute(
                    "SELECT COUNT(*) FROM cards"
                ).fetchone()[0]
            finally:
                connection.close()
    return names, media_map, models, decks, notes, card_count


def validate_deck(apkg: Path, manifest_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_notes = int(manifest["questionCount"])
    expected_subdecks = int(manifest["subdeckCount"])
    expected_media = int(manifest["mediaCount"])

    try:
        names, media_map, models, decks, notes, card_count = load_collection(apkg)
    except (
        OSError,
        ValueError,
        zipfile.BadZipFile,
        sqlite3.Error,
        json.JSONDecodeError,
    ) as error:
        return {
            "valid": False,
            "apkg": str(apkg.resolve()),
            "errors": [str(error)],
        }

    mapped_filenames = set(media_map.values())
    for member in media_map:
        if member not in names:
            errors.append(f"media map key is missing archive payload: {member}")
    if len(media_map) != expected_media:
        errors.append(f"expected {expected_media} media entries, found {len(media_map)}")

    model = next(
        (
            value
            for value in models.values()
            if value.get("name") == manifest["modelName"]
        ),
        None,
    )
    field_names = (
        [field.get("name") for field in model.get("flds", [])]
        if model is not None
        else []
    )
    if model is None:
        errors.append(f"model not found: {manifest['modelName']}")
    elif field_names != list(FIELD_NAMES):
        errors.append("model field order does not match FIELD_NAMES")

    deck_names = {
        value.get("name")
        for value in decks.values()
        if str(value.get("name") or "").startswith(manifest["deckRoot"] + "::")
    }
    expected_deck_names = {
        str(item["deckName"]) for item in manifest.get("years", [])
    }
    if deck_names != expected_deck_names:
        missing = sorted(expected_deck_names - deck_names)
        unexpected = sorted(deck_names - expected_deck_names)
        errors.append(
            f"subdeck mismatch; missing={missing[:3]}, unexpected={unexpected[:3]}"
        )
    if len(deck_names) != expected_subdecks:
        errors.append(
            f"expected {expected_subdecks} subdecks, found {len(deck_names)}"
        )

    if len(notes) != expected_notes:
        errors.append(f"expected {expected_notes} notes, found {len(notes)}")
    if card_count != expected_notes:
        errors.append(f"expected {expected_notes} cards, found {card_count}")
    guids = [guid for guid, _ in notes]
    if len(guids) != len(set(guids)):
        errors.append("duplicate note GUIDs found")

    referenced_media: set[str] = set()
    uid_values: list[str] = []
    invalid_field_counts = 0
    invalid_questions = 0
    if field_names == list(FIELD_NAMES):
        positions = {name: field_names.index(name) for name in FIELD_NAMES}
        for _, packed_fields in notes:
            values = packed_fields.split("\x1f")
            if len(values) != len(FIELD_NAMES):
                invalid_field_counts += 1
                continue
            uid_values.append(values[positions["UID"]])
            answer = values[positions["Answer"]]
            option = values[positions.get(f"Option{answer}", -1)] if answer in "ABCD" else ""
            required = [
                values[positions["UID"]],
                values[positions["Question"]],
                values[positions["OptionA"]],
                values[positions["OptionB"]],
                values[positions["OptionC"]],
                values[positions["OptionD"]],
            ]
            if not all(required) or not option:
                invalid_questions += 1
            diagram = values[positions["DiagramMedia"]]
            for source in image_sources(diagram):
                referenced_media.add(source)
                if source not in mapped_filenames:
                    errors.append(
                        f"DiagramMedia source is not packaged exactly: {source}"
                    )
    if invalid_field_counts:
        errors.append(f"{invalid_field_counts} notes have an invalid field count")
    if invalid_questions:
        errors.append(f"{invalid_questions} notes have incomplete question fields")
    if len(uid_values) != len(set(uid_values)):
        errors.append("duplicate UID fields found")
    unreferenced_media = sorted(mapped_filenames - referenced_media)
    if unreferenced_media:
        errors.append(f"unreferenced packaged media: {unreferenced_media[:5]}")

    return {
        "valid": not errors,
        "apkg": str(apkg.resolve()),
        "notes": len(notes),
        "cards": card_count,
        "subdecks": len(deck_names),
        "media": len(media_map),
        "fields": len(field_names),
        "sizeBytes": apkg.stat().st_size,
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apkg", type=Path, default=DEFAULT_APKG)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    result = validate_deck(args.apkg, args.manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
