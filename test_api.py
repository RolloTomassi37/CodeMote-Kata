"""Exercise the Flask application against temporary files, without network calls."""
from io import BytesIO
import gzip
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import uuid

from app import app, import_bank
from cryptography.fernet import Fernet
import pyotp
import security
from manage import provision
from werkzeug.security import generate_password_hash
TEST_HASH = generate_password_hash('test-only', method="scrypt:1024:8:1")



class ApiTest(unittest.TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.bank = Path(td.name) / "bank.json"
        self.db = Path(td.name) / "storage.sqlite3"
        self.config = patch.dict(app.config, DATABASE=str(self.db), LOCAL=True, STUDY_ART_DIR=None, READER_DIR=None,
                                 TESTING=True, AUTH_KEY=Fernet.generate_key().decode(), RPM=6, DAILY=40, MONTHLY=600)
        self.config.start()
        self.addCleanup(self.config.stop)
        self.client = app.test_client()
        self.client.environ_base["HTTP_X_STUDY_ACCOUNT"] = "owner"
        self.questions = [
            dict(id="q1", kind="choice", module="架构", stem="题干", term="2022年下半年",
                 options={"A": "一", "B": "二"}, answer="B", analysis="二更合适"),
            dict(id="q2", kind="case", module="安全", stem="案例", parts=[dict(
                label="第 1 问", prompt="如何验证？", answer="验证方式")]),
            dict(id="q3", kind="essay", module="网络", stem="论文"),
            dict(id="q4", kind="choice", blocked=True, stem="待核对",
                 options={"A": "一", "B": "二"}, answer="B"),
        ]
        self.persist()
        provision(self.db, TEST_HASH, security.fingerprint("SETUP"))

    def persist(self):
        self.bank.write_text(json.dumps(self.questions), encoding="utf8")
        return import_bank(self.bank, self.db)

    def post(self, path, **data):
        return self.client.post("/api/" + path, json=data)

    def login(self):
        response = self.post("login", username="owner", password="test-only")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["step"],"setup")
        setup = self.post("auth/enroll",code="SETUP")
        self.otp = pyotp.TOTP(setup.json["key"])
        result = self.post("auth/verify",code=self.otp.now())
        self.assertEqual(result.status_code,200)
        self.codes = result.json["codes"]
        return result

    def state(self):
        res = self.client.get("/api/state?minutes=15")
        self.assertEqual(res.status_code, 200)
        return res.get_json()

    def test_scenario_paths(self):
        self.assertEqual(self.client.get("/paths.json").status_code, 404)
        self.login()
        course = self.client.get("/api/chronicle").json["course"]
        paths = course["paths"]
        self.assertEqual(len(paths), 14)
        self.assertEqual(len({p["key"] for p in paths}), len(paths))
        self.assertEqual({p["module"] for p in paths}, {
            "综合知识", "项目管理", "软件工程", "系统架构", "计算机基础", "数据库",
            "计算机网络", "信息安全", "嵌入式系统", "新技术", "法律与知识产权", "专业英语"})
        ids = set()
        linked_history = set()
        for path in paths:
            self.assertTrue(path["refs"])
            for ref in path["refs"]:
                self.assertTrue(course["sources"][ref][1].startswith("https://"))
            for step in path["steps"]:
                key = "path-" + step["id"]
                self.assertRegex(key, r"^path-[a-z0-9-]{1,43}$")
                self.assertNotIn(key, ids)
                ids.add(key)
                linked_history.update(step.get("history", []))
                for field in ("name", "ask", "scene", "method", "recall", "answer", "bridge", "good", "bad"):
                    self.assertTrue(step[field].strip(), (key, field))
                self.assertNotEqual(step["good"], step["bad"])
                self.assertTrue(step["terms"])
        self.assertEqual(len(ids), 108)
        self.assertEqual(linked_history, {e["unique_id"] for e in course["events"]})
        self.assertTrue(ids.isdisjoint(linked_history))
        for key in ("path-tx", "saam"):
            result = self.post("chronicle", event=key, known=True, revision=0)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["reviews"][key]["level"], 1)
        self.assertEqual(set(result.json["reviews"]), {"path-tx", "saam"})
        stale = self.post("chronicle", event="path-tx", known=False, revision=0)
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.post("chronicle", event="path-unknown", known=True, revision=0).status_code, 400)

    def test_chronicle_private_and_independent(self):
        from datetime import date, timedelta
        url = "/api/chronicle"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.post("chronicle").status_code, 401)
        self.assertEqual(self.client.get("/chronicle.json").status_code, 404)
        self.login()
        data = self.client.get(url).json
        self.assertEqual(data["reviews"], {})
        events = data["course"]["events"]
        ids = [e["unique_id"] for e in events]
        self.assertEqual(len(ids), len(set(ids)))
        years = [e["start_date"]["year"] for e in events]
        self.assertEqual(years, sorted(years))
        for event in events:
            lesson = event["lesson"]
            for key in ("title", "people", "place", "opening", "turn", "bridge"):
                self.assertTrue(event["story"][key].strip())
            self.assertIn(lesson["correct"], range(len(lesson["options"])))
            self.assertTrue(lesson["sources"][0][1].startswith("https://"))
        rating = dict(event=ids[0], known=False, revision=0)
        for change in (dict(event="missing"), dict(known=1), dict(revision=False)):
            self.assertEqual(self.post("chronicle", **{**rating, **change}).status_code, 400)
        result = self.post("chronicle", **rating).json
        self.assertEqual(result["reviews"][ids[0]]["due"], result["today"])
        self.assertEqual(self.post("chronicle", **rating).status_code, 409)
        rating.update(known=True, revision=1)
        result = self.post("chronicle", **rating).json
        tomorrow = date.fromisoformat(result["today"]) + timedelta(days=1)
        self.assertEqual(result["reviews"][ids[0]]["due"], tomorrow.isoformat())
        self.assertEqual(self.post("chronicle", **{**rating, "revision": 2}).status_code, 409)
        self.persist()
        self.assertEqual(self.client.get(url).json["reviews"], result["reviews"])
        self.assertEqual(self.state()["attempts"], [])

    def test_recall_intervals(self):
        from datetime import datetime, timedelta
        self.login()
        now = datetime(2026, 12, 28, 8)
        with patch("app.datetime") as clock:
            for revision, interval in enumerate([1, 3, 7, 14, 14, 0, 1]):
                clock.now.return_value = now
                saved = self.post("chronicle", event="saam", known=bool(interval), revision=revision)
                self.assertEqual(saved.status_code, 200)
                now += timedelta(days=interval)
                self.assertEqual(saved.json["reviews"]["saam"]["due"], now.date().isoformat())

    def test_access(self):
        self.assertEqual(self.client.get("/api/state").status_code, 401)
        self.assertEqual(self.client.get("/api/question/q2").status_code, 401)
        self.assertEqual(self.client.get("/private/bank.json").status_code, 404)
        self.assertEqual(self.client.post("/api/login", data="{}").status_code, 415)
        res = self.client.post("/api/login", json={"username":"owner","password": "test-only"},
                               headers={"Origin": "https://another.invalid"})
        self.assertEqual(res.status_code, 403)
        self.login()
        self.assertEqual(self.client.get("/api/question/bad-id").status_code, 404)
        res = self.client.get("/api/question/q1")
        self.assertEqual(res.get_json()["answer"], "B")
        self.assertIn("no-store", res.headers["Cache-Control"])
        state = self.state()
        self.assertNotIn("answer", state["questions"][0])
        self.assertEqual(len(state["questions"]), 4)
        self.assertEqual(len(state["plan"]["subjects"]), 3)
        self.assertEqual(self.post("logout").status_code, 200)
        self.assertEqual(self.client.get("/api/state").status_code, 401)

    def test_prod_cookie_and_password_change(self):
        app.config["LOCAL"] = False
        res = self.client.post("/api/login", json={"username":"owner","password": "test-only"},
                               headers={"Origin": "https://localhost"})
        cookie = res.headers["Set-Cookie"]
        for key in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/arch/"):
            self.assertIn(key, cookie)
        app.config["LOCAL"] = True
        self.login()
        app.config["AUTH_KEY"] = Fernet.generate_key().decode()
        self.assertEqual(self.client.get("/api/state").status_code, 401)

    def test_lockout(self):
        for _ in range(8):
            self.assertEqual(self.post("login", username="owner", password="invalid").status_code, 401)
        self.assertEqual(self.post("login", username="owner", password="test-only").status_code, 429)

    def test_light_state_and_gzip_negotiation(self):
        self.login()  # no Origin header in this login request
        with patch.dict(os.environ, ARCH_AI_KEY=""):
            response = self.client.get("/api/state", headers={"Accept-Encoding": "gzip, deflate, br"})
            self.assertEqual(response.headers["Content-Encoding"], "gzip")
            self.assertIn("Accept-Encoding", response.headers["Vary"])
            self.assertEqual(response.content_length, len(response.data))
            full = json.loads(gzip.decompress(response.data))
            self.assertEqual(set(full), {"profile", "questions", "plan", "drafts", "attempts", "favorites", "aiEnabled", "usage", "aiModel"})
            self.assertFalse(full["aiEnabled"])
            light = self.client.get("/api/state?light=1", headers={"Accept-Encoding": "gzip;q=0, br"})
            self.assertNotIn("Content-Encoding", light.headers)
            self.assertEqual(light.get_json(), {k: v for k, v in full.items() if k != "questions"})
        with patch.dict(os.environ, ARCH_AI_BASE_URL="https://ai.invalid/v1", ARCH_AI_KEY="test",
                        ARCH_AI_MODEL="test-model"):
            self.assertTrue(self.state()["aiEnabled"])
            self.assertTrue(self.client.get("/api/state?light=1").get_json()["aiEnabled"])
        with patch.dict(os.environ, ARCH_AI_BASE_URL="https://bad:port/v1", ARCH_AI_KEY="test",
                        ARCH_AI_MODEL="test-model"):
            self.assertFalse(self.state()["aiEnabled"])

    def test_reason_does_not_change_score_or_duplicate_attempt(self):
        key = str(uuid.uuid4())
        self.assertEqual(self.post("reason", id=key, reason="审题不仔细").status_code, 401)
        self.login()
        self.assertEqual(self.post("reason", id=key, reason="审题不仔细").status_code, 404)
        data = dict(qid="q1", id=key, answer="A", confidence="unsure", reason="", duration=31)
        original = self.post("attempt", **data).get_json()
        self.assertEqual(set(original), {
            "qid", "id", "answer", "confidence", "reason", "duration", "created", "kind", "score"
        })
        changed = dict(original, reason="审题不仔细")
        self.assertEqual(self.post("reason", id=key, reason="审题不仔细").get_json(), changed)
        self.assertEqual(self.post("attempt", **data).get_json(), changed)
        self.assertEqual(self.state()["attempts"], [changed])
        self.assertEqual(self.post("reason", id=key, reason="   ").status_code, 400)

    def test_score_idempotence_and_import(self):
        self.login()
        self.post("favorite", qid="q1", active=True)
        self.post("draft", qid="q1", text="临时")
        self.assertEqual(self.state()["drafts"]["q1"], "临时")
        data = dict(qid="q1", answer="A", id=str(uuid.uuid4()), score=1,
                    confidence="guess", duration=70, reason="概念混淆")
        first = self.post("attempt", **data).get_json()
        self.assertEqual(first["score"], 0)
        self.assertEqual(self.state()["drafts"], {})
        self.post("draft", qid="q1", text="下一轮")
        self.assertEqual(self.post("attempt", **data).get_json(), first)
        self.assertEqual(self.post("attempt", **dict(data, answer="B")).status_code, 409)
        self.assertEqual(self.persist(), 4)
        current = self.state()
        self.assertEqual(current["attempts"], [first])
        self.assertEqual(current["drafts"], {"q1": "下一轮"})
        self.assertEqual(current["favorites"], ["q1"])
        self.questions.append(self.questions[0])
        with self.assertRaises(ValueError):
            self.persist()
        self.assertEqual(self.state()["attempts"], [first])
        self.post("favorite", qid="q1", active=False)
        self.assertFalse(self.state()["favorites"])

    def test_score_validation(self):
        self.login()
        def attempt(qid, answer, score=None):
            return self.post("attempt", id=str(uuid.uuid4()), qid=qid, answer=answer, score=score)
        self.assertEqual(attempt("q1", "B").get_json()["score"], 1)
        self.assertEqual(attempt("q1", "F").status_code, 400)
        self.assertEqual(attempt("q2", "试答", 1.5).status_code, 400)
        self.assertEqual(attempt("q2", "试答", 0.75).get_json()["score"], .75)
        self.assertIsNone(attempt("q3", "论文正文").get_json()["score"])
        self.assertIsNone(attempt("q4", "B", 1).get_json()["score"])
        self.assertEqual(len(self.state()["attempts"]), 4)

    def test_coaching(self):
        self.login()
        self.post("draft", qid="q2", text="不得发送")
        fake = BytesIO(json.dumps({"choices": [{"message": {"content": "模型回复"}}]}).encode())
        with patch("app.urllib.request.build_opener") as opener, patch.dict(os.environ, ARCH_AI_KEY=""):
            for qid in ["q1", "q2", "q3", "q4", None]:
                output = self.post("coach", message="解析", qid=qid).get_json()
                self.assertEqual(output["mode"], "local")
                self.assertTrue(output["reply"])
            opener.assert_not_called()
            with patch.dict(os.environ, ARCH_AI_KEY="dummy", ARCH_AI_MODEL="model",
                            ARCH_AI_BASE_URL="https://ai.invalid/v1"):
                provider = opener.return_value.open
                provider.return_value = fake
                output = self.post("coach", qid="q2", message="解析").get_json()
                self.assertEqual(output, {"mode": "ai", "reply": "模型回复"})
                self.assertNotIn("不得发送", provider.call_args.args[0].data.decode())
                provider.side_effect = TimeoutError
                self.assertEqual(self.post("coach", message="练论文").get_json()["mode"], "local")


if __name__ == "__main__":
    unittest.main()
