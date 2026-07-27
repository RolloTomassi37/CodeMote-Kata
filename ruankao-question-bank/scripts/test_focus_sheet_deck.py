from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_focus_sheet_deck import (
    build_deck,
    load_questions,
    stable_deck_id,
)
from build_focus_sheet_sample import stable_guid
from validate_focus_sheet_deck import validate_deck


ROOT = Path(__file__).resolve().parents[1]


def question(uid: str, year: int, number: int) -> dict[str, object]:
    return {
        "id": uid,
        "year": year,
        "season": "下半年",
        "subject": "综合知识",
        "number": f"第 {number} 题",
        "topic": "软件架构 / 样例",
        "isRecall": False,
        "verified": True,
        "status": "已校验",
        "stem": f"样例题目 {number}",
        "options": {"A": "选项 A", "B": "选项 B", "C": "选项 C", "D": "选项 D"},
        "answer": "B",
        "analysis": "基础解析",
        "knowledgeZh": "中文知识点",
        "knowledgeEn": "English note.",
        "source": "测试题源",
        "sourceId": f"source-{year}",
        "sourcePage": number,
    }


class FocusSheetDeckTests(unittest.TestCase):
    def test_real_seed_contains_all_complete_multiple_choice_questions(self) -> None:
        questions = load_questions(ROOT / "backend" / "seed" / "questions.json")
        self.assertEqual(len(questions), 1003)
        self.assertEqual(len({item["id"] for item in questions}), 1003)
        self.assertEqual({item["subject"] for item in questions}, {"综合知识"})

    def test_builds_year_subdecks_and_reuses_sample_guid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            seed = root / "questions.json"
            enrichment_dir = root / "anki"
            media_dir = enrichment_dir / "media"
            output_dir = root / "output"
            media_dir.mkdir(parents=True)
            questions = [
                question("question-2025-1", 2025, 1),
                question("question-2025-2", 2025, 2),
                question("question-2023-1", 2023, 1),
            ]
            seed.write_text(
                json.dumps(questions, ensure_ascii=False),
                encoding="utf-8",
            )
            diagram = media_dir / "_sample.svg"
            diagram.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"></svg>',
                encoding="utf-8",
            )
            (enrichment_dir / "focus-sheet-rich.json").write_text(
                json.dumps(
                    {
                        "uid": "question-2025-1",
                        "diagramPath": "media/_sample.svg",
                        "displayTopic": "软件架构 / 富化样例",
                        "codexAnalysisZh": {"考点定位": "测试深度解析"},
                        "technicalNotesEn": [
                            {"heading": "Core idea", "body": "A focused test note."}
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            manifest = build_deck(seed, enrichment_dir, output_dir)

            self.assertEqual(manifest["questionCount"], 3)
            self.assertEqual(manifest["subdeckCount"], 2)
            self.assertEqual(manifest["mediaCount"], 1)
            self.assertEqual(manifest["coverage"]["richEnrichment"], 1)
            self.assertIn(
                "<title>Codemote-kata · Focus Sheet 全量选择题预览</title>",
                Path(manifest["preview"]).read_text(encoding="utf-8"),
            )
            result = validate_deck(
                Path(manifest["apkg"]),
                Path(manifest["manifest"]),
            )
            self.assertTrue(result["valid"], result["errors"])
            self.assertEqual(result["notes"], 3)
            self.assertEqual(result["subdecks"], 2)

    def test_duplicate_question_ids_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "questions.json"
            item = question("duplicate", 2025, 1)
            path.write_text(
                json.dumps([item, item], ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate id"):
                load_questions(path)

    def test_identifiers_are_stable(self) -> None:
        self.assertEqual(stable_deck_id(2025), stable_deck_id(2025))
        self.assertNotEqual(stable_deck_id(2025), stable_deck_id(2023))
        self.assertEqual(stable_guid("same-question"), stable_guid("same-question"))


if __name__ == "__main__":
    unittest.main()
