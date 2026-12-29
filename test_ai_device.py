"""Check opt-in AI in guest mode without sending traffic off this device."""
import hashlib
import json
import os
import time
import unittest
from io import BytesIO
from unittest.mock import patch

from test_api import ApiTest as _Base


class TutorTests(unittest.TestCase):
    setUp = _Base.setUp
    persist = _Base.persist
    state = _Base.state
    post = _Base.post
    login = _Base.login

    def configure(self):
        self.login()
        config = patch.dict(os.environ, ARCH_AI_KEY="dummy-key", ARCH_AI_MODEL="test-model",
                            ARCH_AI_BASE_URL="https://local.invalid/v1")
        config.start()
        self.addCleanup(config.stop)

    def submit(self, path, **kwargs):
        result = self.post(path, **kwargs)
        self.assertEqual(result.status_code, 200)
        return result.json

    def test_prompt_and_history(self):
        self.configure()
        self.submit("draft", qid="q3", text="never-send-this")
        self.assertTrue(self.state()["aiEnabled"])
        pairs = [{"question":"ask"+str(i),"reply":"reply"+str(i)} for i in range(5)]
        with patch("app.urllib.request.build_opener") as opener:
            send = opener.return_value.open
            for prompt in ["讲解本题","给我一点提示"]:
                send.return_value = BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}')
                result=self.submit("coach",qid="q1",message=prompt,history=pairs)
                self.assertEqual(result,{"mode":"ai","reply":"ok"})
                req=send.call_args.args[0]
                body=json.loads(req.data)
                self.assertEqual(req.full_url,"https://local.invalid/v1/chat/completions")
                self.assertEqual(body["model"],"test-model")
                self.assertNotIn(b"never-send-this",req.data)
                self.assertNotIn(b"private-file",req.data)
                self.assertNotIn(b"dummy-key",req.data)
                self.assertNotIn(b"ask0",req.data)
                self.assertEqual(len(body["messages"]),2 if "提示" in prompt else 8)
                self.assertEqual('"answer"' in body["messages"][-1]["content"],"提示" not in prompt)
            send.side_effect=TimeoutError
            result=self.submit("coach",message="今天怎么练")
            self.assertEqual(result["mode"],"local")
            self.assertIn("暂时不可用",result["reply"])


    def test_minute_limit_and_payload(self):
        self.configure()
        self.assertEqual(self.post("coach", message="a"*4001).status_code,400)
        with patch("app.ai_coaching",return_value="ok") as model:
            for _ in range(6):
                self.assertEqual(self.submit("coach", message="练习")["mode"], "ai")
            self.assertEqual(self.submit("coach",message="练习")["mode"], "local")
            self.assertEqual(model.call_count,6)

    def test_quota_across_sessions_and_failures(self):
        import app
        self.configure()
        app.app.config.update(DAILY=2)
        now = int(time.time())
        with patch("app.ai_coaching",side_effect=TimeoutError) as model:
            self.submit("coach",message="练习",local=True)
            self.submit("coach",message="练习")
            other = app.app.test_client()
            other.environ_base["HTTP_X_STUDY_ACCOUNT"]="owner"
            with patch("time.time",return_value=now+35):
                other.post("/api/login",json={"username":"owner","password":"test-only"})
                self.assertEqual(other.post("/api/auth/verify",json={"code":self.otp.at(now+35)}).status_code,200)
                other.post("/api/coach",json={"message":"再次请求"})
                self.assertIn("今日",self.submit("coach",message="练习")["reply"])
                self.assertEqual(self.state()["usage"]["day"],2)
                app.app.config.update(DAILY=100,MONTHLY=2)
                self.assertIn("本月",self.submit("coach",message="练习")["reply"])
                self.assertEqual(model.call_count,2)

    def test_pause_and_resume(self):
        self.configure()
        with patch("app.ai_coaching",return_value="ok") as model:
            self.submit("security",op="pause")
            self.assertFalse(self.state()["aiEnabled"])
            self.assertEqual(self.submit("coach",message="练习")["mode"],"local")
            self.assertNotEqual(self.post("security",op="resume").status_code,200)
            model.assert_not_called()
            now=int(time.time())+35
            with patch("time.time",return_value=now):
                self.submit("security",op="resume",password="test-only",code=self.otp.at(now))
                self.assertTrue(self.state()["aiEnabled"])
                self.assertEqual(self.submit("coach",message="练习")["mode"],"ai")
                self.assertEqual(model.call_count,1)

    def test_one_active_model_call(self):
        self.configure()
        def nested(*args):
            from app import app
            c=app.test_client()
            c.environ_base["HTTP_X_STUDY_ACCOUNT"]="owner"
            c.set_cookie("arch_secure",self.client.get_cookie("arch_secure").value)
            res=c.post("/api/coach",json={"message":"重复提交"})
            self.assertIn("正在回答",res.json["reply"])
            return "ok"
        with patch("app.ai_coaching",side_effect=nested) as model:
            self.assertEqual(self.submit("coach",message="练习")["mode"],"ai")
            self.assertEqual(model.call_count,1)
        self.assertEqual(self.state()["usage"]["day"],1)


del _Base
