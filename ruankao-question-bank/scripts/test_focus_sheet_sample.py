from pathlib import Path
import sys
import json
import tempfile
import unittest
import zipfile
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_focus_sheet_sample import build_sample, load_sample
from focus_sheet_template import (
    BACK_TEMPLATE,
    CARD_CSS,
    FIELD_NAMES,
    FRONT_TEMPLATE,
    build_fields,
    render_preview,
)
from validate_focus_sheet_sample import sqlite_temp_dir, validate_apkg


ROOT = Path(__file__).resolve().parents[1]


class FocusSheetSampleTests(unittest.TestCase):
    def test_build_sample_packages_one_note_and_diagram(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest = build_sample(
                ROOT / "backend" / "seed" / "questions.json",
                ROOT / "data" / "anki" / "focus-sheet-manchester.json",
                ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg",
                Path(temporary),
            )
            apkg = Path(manifest["apkg"])
            preview = Path(manifest["preview"])
            self.assertTrue(apkg.exists())
            self.assertTrue(preview.exists())
            self.assertEqual(manifest["noteCount"], 1)
            self.assertEqual(manifest["fieldCount"], 32)
            self.assertEqual(
                manifest["deckName"],
                "软考高级::系统架构设计师::Focus Sheet 样例",
            )
            with zipfile.ZipFile(apkg) as archive:
                media = json.loads(archive.read("media"))
                self.assertEqual(list(media.values()), ["_codemote_manchester.svg"])

    def test_focus_sheet_model_preserves_empty_legacy_background_fields(self) -> None:
        expected_fields = (
            "UID", "Year", "Season", "Subject", "Number", "Topic", "Recall",
            "Verified", "Status", "Question", "OptionA", "OptionB", "OptionC",
            "OptionD", "Answer", "Analysis", "KnowledgeZh", "KnowledgeEn",
            "Source", "Background", "BackgroundSource", "CardIndex", "CardTotal",
            "RecallCue", "AnswerSummary", "CodexAnalysisZh", "TechnicalNotesEn",
            "EnglishTerms", "ReferenceLinks", "DiagramMedia", "QualityNote",
            "AnalysisMeta",
        )
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        sample["Background"] = '<img src="legacy-hero.jpg">'
        sample["BackgroundSource"] = "legacy-v4"

        fields = build_fields(sample, "_codemote_manchester.svg")

        self.assertEqual(FIELD_NAMES, expected_fields)
        self.assertEqual(tuple(fields), expected_fields)
        self.assertEqual(fields["Background"], "")
        self.assertEqual(fields["BackgroundSource"], "")
        self.assertNotIn("legacy-hero.jpg", "".join(fields.values()))
        self.assertNotIn("legacy-v4", "".join(fields.values()))

    def test_sqlite_temp_dir_creates_missing_windows_temp_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            system_drive = Path(temporary) / "mock-drive"
            expected = system_drive / "Temp"
            fake_os = mock.Mock()
            fake_os.name = "nt"
            fake_os.environ = {"SystemDrive": str(system_drive)}

            self.assertFalse(expected.exists())
            with mock.patch("validate_focus_sheet_sample.os", fake_os):
                actual = sqlite_temp_dir()

            self.assertEqual(Path(actual), expected)
            self.assertTrue(expected.is_dir())

    def test_validator_reports_temp_directory_creation_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest = build_sample(
                ROOT / "backend" / "seed" / "questions.json",
                ROOT / "data" / "anki" / "focus-sheet-manchester.json",
                ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg",
                Path(temporary),
            )
            with mock.patch(
                "validate_focus_sheet_sample.sqlite_temp_dir",
                side_effect=OSError("ASCII temp directory is not writable"),
            ):
                result = validate_apkg(Path(manifest["apkg"]))

            self.assertFalse(result["valid"])
            self.assertIn("ASCII temp directory is not writable", result["errors"])

    def test_load_sample_merges_canonical_question_and_enrichment(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        self.assertEqual(sample["id"], "2025-下半年-综合资料-d02fb06aaa-p0003-q1")
        self.assertEqual(sample["answer"], "C")
        self.assertEqual(sample["options"]["C"], "曼彻斯特编码")
        self.assertEqual(
            set(sample["codexAnalysisZh"]),
            {"考点定位", "逐项判断", "解题思路", "易错点", "延伸知识"},
        )
        self.assertGreaterEqual(len(sample["technicalNotesEn"]), 3)
        self.assertGreaterEqual(len(sample["references"]), 3)

    def test_focus_sheet_template_preserves_content_layers(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        fields = build_fields(sample, "_codemote_manchester.svg")
        front = render_preview(FRONT_TEMPLATE, fields)
        back = render_preview(BACK_TEMPLATE, fields)
        self.assertNotIn("曼彻斯特编码</b>", front)
        self.assertIn("题库已有解析", back)
        self.assertIn("Codex 中文深度解析", back)
        self.assertIn("English Technical Notes", back)
        self.assertIn(sample["knowledgeZh"], back)
        self.assertIn(sample["knowledgeEn"], back)
        self.assertIn("_codemote_manchester.svg", back)
        self.assertIn(".nightMode", CARD_CSS)
        self.assertNotIn("http://", CARD_CSS)
        self.assertNotIn("https://", CARD_CSS)
        self.assertIn("CodexAnalysisZh", FIELD_NAMES)

    def test_focus_sheet_template_escapes_data_and_hides_empty_layers(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        sample["stem"] = '<b onclick="unsafe()">Question</b>'
        sample["qualityNote"] = ""
        fields = build_fields(sample, "")
        front = render_preview(FRONT_TEMPLATE, fields)
        back = render_preview(BACK_TEMPLATE, fields)

        self.assertIn("&lt;b onclick=&quot;unsafe()&quot;&gt;Question&lt;/b&gt;", front)
        self.assertNotIn("fs-diagram", back)
        self.assertNotIn("fs-quality-note", back)


if __name__ == "__main__":
    unittest.main()
