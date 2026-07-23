from pathlib import Path
import sys
import json
import tempfile
import unittest
import zipfile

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
            with zipfile.ZipFile(apkg) as archive:
                media = json.loads(archive.read("media"))
                self.assertIn("_codemote_manchester.svg", media.values())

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
