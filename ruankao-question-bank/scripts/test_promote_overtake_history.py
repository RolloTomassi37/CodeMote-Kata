import json
import unittest
from pathlib import Path

from scripts.promote_overtake_history import is_publishable, promote_candidates


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def question(**overrides):
    value = {
        "id": "overtake-2010-q001",
        "year": 2010,
        "season": "下半年",
        "subject": "综合知识",
        "number": "第 1 题",
        "topic": "计算机系统",
        "primaryCategory": "计算机组成与体系结构",
        "isRecall": False,
        "verified": False,
        "status": "历史候选-待校验",
        "stem": "示例题干",
        "options": {"A": "选项 A", "B": "选项 B", "C": "选项 C", "D": "选项 D"},
        "answer": "A",
        "analysis": "示例解析",
        "source": "历史试题",
        "sourceId": "overtake-2010",
    }
    value.update(overrides)
    return value


class PromotionRulesTest(unittest.TestCase):
    def test_accepts_complete_text_question(self):
        self.assertTrue(is_publishable(question()))

    def test_rejects_question_that_requires_an_image(self):
        self.assertFalse(is_publishable(question(status="历史候选-含图待校验")))

    def test_rejects_empty_text_option(self):
        self.assertFalse(is_publishable(question(options={"A": "", "B": "B", "C": "C", "D": "D"})))

    def test_retracts_previously_published_question_when_it_requires_media(self):
        published = question(status="历史真题-待校验")
        downgraded = question(status="历史候选-含图待校验")

        merged, promoted, excluded = promote_candidates([published], [downgraded])

        self.assertEqual(merged, [])
        self.assertEqual(promoted, [])
        self.assertEqual(excluded, {"requires_media": 1})

    def test_promotes_real_corpus_without_duplicate_ids(self):
        candidates = json.loads((PROJECT_ROOT / "data" / "overtake-history-classified.json").read_text(encoding="utf-8"))
        base = json.loads((PROJECT_ROOT / "backend" / "seed" / "questions.json").read_text(encoding="utf-8"))

        merged, promoted, excluded = promote_candidates(base, candidates)
        original = [item for item in base if not item["id"].startswith("overtake-")]

        self.assertEqual(len(promoted), 550)
        self.assertEqual(excluded, {"requires_media": 50})
        self.assertEqual(len(merged), len(original) + 550)
        self.assertEqual(len({item["id"] for item in merged}), len(merged))
        self.assertEqual({item["year"] for item in promoted}, set(range(2009, 2017)))
        self.assertTrue(all(item["status"] == "历史真题-待校验" for item in promoted))
        self.assertTrue(all(not item["verified"] for item in promoted))
        rerun, _, _ = promote_candidates(merged, candidates)
        self.assertEqual(rerun, merged)


if __name__ == "__main__":
    unittest.main()
