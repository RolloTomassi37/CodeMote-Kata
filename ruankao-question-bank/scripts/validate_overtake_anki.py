from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_APKG = (
    PROJECT_ROOT
    / "output"
    / "anki"
    / "overtake-classified"
    / "系统架构设计师_2009-2016历史真题_按题型分类_V1.apkg"
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the classified history APKG")
    parser.add_argument("--apkg", type=Path, default=DEFAULT_APKG)
    args = parser.parse_args()
    manifest_path = args.apkg.parent / "build-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    with zipfile.ZipFile(args.apkg) as archive:
        names = set(archive.namelist())
        collection_name = "collection.anki2" if "collection.anki2" in names else "collection.anki21"
        if collection_name not in names:
            raise ValueError("APKG does not contain an Anki collection")
        media_map = json.loads(archive.read("media"))
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / collection_name
            database.write_bytes(archive.read(collection_name))
            connection = sqlite3.connect(database)
            note_count = connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            card_count = connection.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
            deck_json = connection.execute("SELECT decks FROM col").fetchone()[0]
            deck_names = [
                value["name"]
                for value in json.loads(deck_json).values()
                if value["name"].startswith(manifest["deckRoot"] + "::")
            ]
            connection.close()
    if note_count != 600:
        errors.append(f"expected 600 notes, found {note_count}")
    if card_count != 600:
        errors.append(f"expected 600 cards, found {card_count}")
    if len(deck_names) != manifest["subdeckCount"]:
        errors.append(
            f"expected {manifest['subdeckCount']} subdecks, found {len(deck_names)}"
        )
    if len(media_map) != manifest["packageMediaCount"]:
        errors.append(
            f"expected {manifest['packageMediaCount']} media entries, found {len(media_map)}"
        )
    missing_archive_entries = sorted(entry for entry in media_map if entry not in names)
    if missing_archive_entries:
        errors.append(f"media archive entries missing: {missing_archive_entries[:5]}")
    result = {
        "valid": not errors,
        "apkg": str(args.apkg.resolve()),
        "notes": note_count,
        "cards": card_count,
        "subdecks": len(deck_names),
        "media": len(media_map),
        "sizeBytes": args.apkg.stat().st_size,
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
