from pathlib import Path
import sys
import json
import sqlite3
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
            self.assertIn(
                "<title>Codemote-kata · Focus Sheet 预览</title>",
                preview.read_text(encoding="utf-8"),
            )
            self.assertEqual(manifest["noteCount"], 1)
            self.assertEqual(manifest["fieldCount"], 34)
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
            "AnalysisMeta", "DisplayTopic", "AnswerText",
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
        self.assertEqual(fields["Topic"], "计算机网络 / 曼彻斯特编码")
        self.assertEqual(fields["DisplayTopic"], "计算机网络 / 线路编码与自同步")
        self.assertEqual(fields["AnswerText"], "曼彻斯特编码")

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

    def test_validator_rejects_missing_mapped_media_payload(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            manifest = build_sample(
                ROOT / "backend" / "seed" / "questions.json",
                ROOT / "data" / "anki" / "focus-sheet-manchester.json",
                ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg",
                temporary_path,
            )
            source_apkg = Path(manifest["apkg"])
            broken_apkg = temporary_path / "missing-media-payload.apkg"
            with zipfile.ZipFile(source_apkg) as source:
                media = json.loads(source.read("media"))
                missing_member = next(iter(media))
                with zipfile.ZipFile(broken_apkg, "w") as destination:
                    for member in source.infolist():
                        if member.filename != missing_member:
                            destination.writestr(member, source.read(member.filename))

            result = validate_apkg(broken_apkg)

            self.assertFalse(result["valid"])
            self.assertIn(
                f"media map key is missing archive payload: {missing_member}",
                result["errors"],
            )

    def test_validator_rejects_diagram_src_with_mapped_filename_as_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            manifest = build_sample(
                ROOT / "backend" / "seed" / "questions.json",
                ROOT / "data" / "anki" / "focus-sheet-manchester.json",
                ROOT / "data" / "anki" / "media" / "_codemote_manchester.svg",
                temporary_path,
            )
            source_apkg = Path(manifest["apkg"])
            broken_apkg = temporary_path / "invalid-diagram-src.apkg"
            with zipfile.ZipFile(source_apkg) as source:
                collection_name = next(
                    name
                    for name in ("collection.anki2", "collection.anki21")
                    if name in source.namelist()
                )
                database = temporary_path / collection_name
                database.write_bytes(source.read(collection_name))
                connection = sqlite3.connect(str(database))
                try:
                    note_id, packed_fields = connection.execute(
                        "SELECT id, flds FROM notes"
                    ).fetchone()
                    values = packed_fields.split("\x1f")
                    values[FIELD_NAMES.index("DiagramMedia")] = (
                        '<img src="_codemote_manchester.svg.missing">'
                    )
                    connection.execute(
                        "UPDATE notes SET flds = ? WHERE id = ?",
                        ("\x1f".join(values), note_id),
                    )
                    connection.commit()
                finally:
                    connection.close()

                with zipfile.ZipFile(broken_apkg, "w") as destination:
                    for member in source.infolist():
                        payload = (
                            database.read_bytes()
                            if member.filename == collection_name
                            else source.read(member.filename)
                        )
                        destination.writestr(member, payload)

            result = validate_apkg(broken_apkg)

            self.assertFalse(result["valid"])
            self.assertIn(
                "DiagramMedia field in note 1 must contain an <img> whose src "
                "exactly matches mapped media filename _codemote_manchester.svg",
                result["errors"],
            )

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
        metadata = front.split('<section class="fs-body">', 1)[0]
        footer = front.split('<footer class="fs-footer">', 1)[1]
        self.assertNotIn("曼彻斯特编码", metadata)
        self.assertNotIn(fields["AnswerText"], footer)
        self.assertNotIn(fields["Topic"], front)
        self.assertEqual(front.count(fields["AnswerText"]), 1)
        self.assertIn("计算机网络 / 线路编码与自同步", footer)
        self.assertIn("CODEMOTE-KATA", front)
        self.assertIn("SINGLE CHOICE · 单项选择", front)
        self.assertEqual(front.count("已校验"), 1)
        self.assertEqual(fields["Status"], "")
        self.assertIn('<b class="fs-answer-letter">C</b>', back)
        self.assertIn('<span class="fs-answer-text">曼彻斯特编码</span>', back)
        self.assertIn('<p class="fs-answer-mnemonic">', back)
        self.assertIn("题库已有解析", back)
        self.assertIn("AI 中文深度解析", back)
        self.assertIn("English Technical Notes", back)
        self.assertIn(sample["knowledgeZh"], back)
        self.assertIn(sample["knowledgeEn"], back)
        self.assertIn("_codemote_manchester.svg", back)
        self.assertIn(".nightMode", CARD_CSS)
        self.assertIn("--fs-primary: #4338ca", CARD_CSS)
        self.assertIn("--fs-teal: #0f766e", CARD_CSS)
        self.assertIn("--fs-amber: #a84d08", CARD_CSS)
        self.assertNotIn("gradient", CARD_CSS)
        self.assertNotIn("http://", CARD_CSS)
        self.assertNotIn("https://", CARD_CSS)
        self.assertIn("CodexAnalysisZh", FIELD_NAMES)
        self.assertEqual(FIELD_NAMES[-2:], ("DisplayTopic", "AnswerText"))

    def test_reference_links_omit_unsafe_schemes(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        sample["references"] = [
            *sample["references"],
            {
                "publisher": "Safe",
                "title": "HTTP URL",
                "url": "http://example.test/reference",
            },
            {
                "publisher": "Unsafe",
                "title": "Script URL",
                "url": "javascript:alert(document.domain)",
            },
        ]

        links = build_fields(sample, "")["ReferenceLinks"]

        self.assertIn("https://www.microchip.com/", links)
        self.assertIn("http://example.test/reference", links)
        self.assertNotIn("javascript:", links)
        self.assertNotIn("Script URL", links)

    def test_verified_status_normalization_preserves_other_statuses(self) -> None:
        sample = load_sample(
            ROOT / "backend" / "seed" / "questions.json",
            ROOT / "data" / "anki" / "focus-sheet-manchester.json",
        )
        for duplicate_status in ("已校验", "已完成"):
            with self.subTest(status=duplicate_status):
                sample["status"] = duplicate_status
                self.assertEqual(build_fields(sample, "")["Status"], "")

        sample["status"] = "待复核"
        self.assertEqual(build_fields(sample, "")["Status"], "待复核")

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
