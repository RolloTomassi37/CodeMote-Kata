"""Run with python -B -m unittest test_coach."""
import json
import unittest
from unittest.mock import patch

import coach


NOW = 1_800_000_000


def question(qid, kind="choice", module="软件工程", blocked=False):
    return {"id": qid, "kind": kind, "module": module, "term": "2022年下半年",
            "blocked": blocked, "source": "real"}


def attempt(qid, ago=0, score=1.0, confidence="sure", reason=""):
    return {"qid": qid, "created": NOW - ago * 3600,
            "confidence": confidence, "score": score, "reason": reason}


class CoachTests(unittest.TestCase):
    def setUp(self):
        self.clock = patch("coach.time.time", return_value=NOW)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.bank = [
            question("a"), question("b"), question("c", module="数据库"),
            question("d", "case"), question("e", "essay"),
            question("x", blocked=True)
        ]

    def plan(self, *history, minutes=30):
        return coach.build_plan(self.bank, history, minutes)

    def test_cold_start_is_stable_and_mixed(self):
        plan = self.plan()
        self.assertEqual(plan, self.plan())
        self.assertEqual([task["kind"] for task in plan["tasks"]], list(coach.KINDS))
        self.assertTrue("c" in plan["tasks"][0]["ids"][:2])
        self.assertTrue(all(s["accuracy"] is None for s in plan["subjects"]))
        self.assertEqual(plan["weak"], [])
        self.assertEqual(plan["due"], [])
        json.dumps(plan, allow_nan=False)

    def test_unavailable_and_unknown_are_excluded(self):
        self.bank = [question("x", blocked=True)]
        plan = self.plan(attempt("x", 9, 0), attempt("gone", 9, 0))
        for key in ("due", "weak", "tasks"):
            self.assertFalse(plan[key])
        self.assertEqual(plan["subjects"][0]["count"], 0)

    def test_schedule_respects_time_and_kind(self):
        lookup = {q["id"]: q for q in self.bank}
        for minutes in (1, 5, 10, 15, 20, 30, 45, 60, 90, 180, 240):
            plan = self.plan(attempt("b", 12, 0), attempt("e", 1), minutes=minutes)
            ids = [qid for t in plan["tasks"] for qid in t["ids"]]
            self.assertEqual(ids[0], "b")
            self.assertNotIn("x", ids)
            self.assertEqual(len(ids), len(set(ids)))
            self.assertLessEqual(sum(t["minutes"] for t in plan["tasks"]), minutes)
            for task in plan["tasks"]:
                self.assertGreater(task["minutes"], 0)
                self.assertGreater(len(task["ids"]), 0)
                self.assertTrue(all(lookup[k]["kind"] == task["kind"] for k in task["ids"]))

    def test_independent_skill_scores(self):
        plan = self.plan(attempt("a", 12, 0), attempt("a"), attempt("b", score=0),
                         attempt("d", score=.72), attempt("e", score=None))
        self.assertEqual([s["accuracy"] for s in plan["subjects"]], [50, 72, None])
        self.assertEqual([s["count"] for s in plan["subjects"]], [2, 1, 1])
        self.assertEqual([s["scored"] for s in plan["subjects"]], [2, 1, 0])
        self.assertEqual([w["kind"] for w in plan["weak"]], ["choice", "case"])
        self.assertEqual(plan["subjects"][2]["skill"], "表达")

    def test_low_confidence_does_not_grant_long_interval(self):
        plan = self.plan(attempt("a", 12, confidence="guess"),
                         attempt("b", 12, confidence="unsure"),
                         attempt("c", 12))
        self.assertEqual(plan["due"], ["a"])
        self.assertEqual(plan["review"]["guessedCorrect"], 1)
        self.assertEqual(plan["review"]["next"], NOW + 12 * 3600)
        self.assertEqual(plan["tasks"][0]["ids"][0], "a")

    def test_early_redo_cannot_skip_a_due_date(self):
        for gap in (1, 2, 3):
            plan = self.plan(attempt("a", 4, 0), attempt("a", gap))
            self.assertEqual(plan["due"], ["a"])
            self.assertEqual(plan["subjects"][0]["accuracy"], 100)
        self.assertEqual(self.plan(attempt("a", 25), attempt("a", 10))["due"], ["a"])
        self.assertEqual(self.plan(attempt("a", 50), attempt("a", 25))["due"], [])
        self.assertEqual(self.plan(attempt("a", 100), attempt("a", 75))["due"], ["a"])

    def test_mistake_resets_interval_and_selects_review_hint(self):
        plan = self.plan(attempt("d", 600), attempt("d", 400),
                         attempt("d", 4, score=.4, reason="遗漏关键词"))
        self.assertEqual(plan["due"], ["d"])
        self.assertEqual(plan["tasks"][0]["kind"], "case")
        self.assertIn("小问", plan["review"]["advice"])
        self.assertEqual(plan["review"]["reasonCount"], 1)

    def test_focus_and_early_fallback(self):
        self.bank = [question("a"), question("b"), question("c", module="数据库")]
        plan = self.plan(attempt("a", score=0))
        self.assertEqual(plan["tasks"][0]["ids"], ["b", "c"])
        self.bank = [question("a")]
        plan = self.plan(attempt("a", score=1))
        self.assertEqual(plan["due"], [])
        self.assertIn("提前", plan["tasks"][0]["description"])

    def test_transfer_without_sharing_scores(self):
        self.bank.extend([question("case2", "case", "软件工程"),
                          question("case3", "case", "数据库")])
        p = self.plan(attempt("c", 10, 0))
        self.assertEqual(p["tasks"][0]["module"], "数据库")
        self.assertEqual(p["tasks"][1]["ids"], ["case3"])
        self.assertIsNone(p["subjects"][1]["accuracy"])
        p = self.plan(attempt("c", 10, 0), attempt("d", 1, 0.2))
        self.assertEqual(p["tasks"][1]["ids"], ["case2"])

    def test_headline_only_includes_todays_budget(self):
        self.bank = [question(str(n)) for n in range(100)]
        p = self.plan(*(attempt(str(n), 24, 0) for n in range(100)), minutes=6)
        self.assertEqual(len(p["due"]), 100)
        self.assertEqual(p["tasks"][0]["dueCount"], 4)
        self.assertIn("4 道", p["headline"])

    def test_malformed_records_are_not_scores(self):
        plan = self.plan(attempt("a", score=float("nan")),
                         {"qid": "b", "created": None}, attempt("c", ago=-100))
        self.assertEqual(plan["subjects"][0]["count"], 1)
        self.assertEqual(plan["subjects"][0]["scored"], 0)
        json.dumps(plan, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
