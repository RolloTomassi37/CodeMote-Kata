from pathlib import Path
import sys
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_focus_sheet_sample import load_sample


ROOT = Path(__file__).resolve().parents[1]


class FocusSheetSampleTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
