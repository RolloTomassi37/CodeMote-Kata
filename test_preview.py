"""r6 removes guest access. Verify that only both factors unlock the private account."""
import os
import time
import unittest
import sqlite3
from unittest.mock import patch
from cryptography.fernet import Fernet
import pyotp
import test_api
from app import app
import security


class PrivateTest(unittest.TestCase):
    setUp = test_api.ApiTest.setUp
    persist = test_api.ApiTest.persist
    state = test_api.ApiTest.state
    post = test_api.ApiTest.post
    login = test_api.ApiTest.login

    def first(self, client, remember=False):
        return client.post("/api/login",json={"username":"owner","password":"test-only","remember":remember})

    def verify(self, client, code):
        return client.post("/api/auth/verify",json={"code":code})

    def test_previous_cookies_and_preview_cannot_authorize(self):
        for name in ['arch_session','arch_preview','arch_tutor_device']:
            self.client.set_cookie(name,'a'*43)
        with patch.dict(os.environ,ARCH_PREVIEW='1',ARCH_AI_DEVICE_HASH='a'*64), patch("app.ai_coaching") as model:
            self.assertEqual(self.post("coach/device",code="a").status_code,401)
            self.assertEqual(self.first(self.client).json,{"step":"setup"})
            self.assertIsNone(self.client.get_cookie('arch_secure'))
            for path in ["state","question/q1","security"]:
                self.assertEqual(self.client.get("/api/"+path).status_code,401)
            self.assertEqual(self.post("coach",message="test").status_code,401)
            model.assert_not_called()

    def test_enroll_guard_and_no_plaintext_factor(self):
        self.assertEqual(self.post("auth/enroll",code="SETUP").status_code,410)
        self.first(self.client)
        self.assertNotEqual(self.post("auth/enroll",code="wrong").status_code,200)
        a=self.post("auth/enroll",code="SETUP")
        self.assertIn("no-store",a.headers["Cache-Control"])
        self.assertTrue(a.json["qr"].startswith("data:image/svg+xml;base64,"))
        self.assertEqual(self.verify(self.client,"000").status_code,400)
        self.assertEqual(self.client.get("/api/state").status_code,401)
        otp=pyotp.TOTP(a.json["key"])
        success=self.verify(self.client,otp.now())
        self.assertEqual(len(success.json["codes"]),8)
        self.assertIn("Max-Age=43200",success.headers["Set-Cookie"])
        self.assertEqual(self.verify(self.client,otp.now()).status_code,410)
        with sqlite3.connect(self.db) as db:
            h,f=db.execute("select setup_hash,factor from users where id=1").fetchone()
            self.assertIsNone(h)
            self.assertNotIn(a.json["key"].encode(),f)
            self.assertEqual(len(db.execute("select * from auth_pending").fetchall()),0)
            self.assertNotIn(success.json["codes"][0],str(db.execute("select * from backup_codes").fetchall()))

    def test_expiry_and_challenge_retry_limit(self):
        self.first(self.client)
        for _ in range(5):
            self.assertEqual(self.post("auth/enroll",code="bad").status_code,400)
        self.assertEqual(self.post("auth/enroll",code="SETUP").status_code,410)
        self.first(self.client)
        with patch("time.time",return_value=time.time()+650):
            self.assertEqual(self.post("auth/enroll",code="SETUP").status_code,410)

    def test_replay_sync_sessions_and_expiry(self):
        self.login()
        self.post("favorite",qid="q1",active=True)
        other=app.test_client()
        self.assertEqual(self.first(other,True).json["step"],"otp")
        self.assertEqual(self.verify(other,self.otp.now()).status_code,400)
        now=int(time.time())+40
        with patch("time.time",return_value=now):
            r=self.verify(other,self.otp.at(now))
            self.assertEqual(r.status_code,200)
            self.assertIn("Max-Age=604800",r.headers["Set-Cookie"])
            self.assertEqual(other.get("/api/state").json["favorites"],["q1"])
            self.assertEqual(len(self.client.get("/api/security").json["sessions"]),2)
        with patch("time.time",return_value=now+40):
            r=self.post("security",op="others",password="test-only",code=self.otp.at(now+40))
            self.assertTrue(r.json["ok"])
            self.assertEqual(other.get("/api/state").status_code,401)
            self.assertEqual(self.client.get("/api/state").status_code,200)
        with patch("time.time",return_value=now+8*86400):
            self.assertEqual(self.client.get("/api/state").status_code,401)

    def test_recovery_replaces_old_device_and_pending_links(self):
        self.login()
        a,b=app.test_client(),app.test_client()
        for client in [a,b]:
            self.first(client)
            self.assertEqual(client.post("/api/auth/enroll",json={"code":"SETUP"}).status_code,400)
            r=client.post("/api/auth/enroll",json={"code":self.codes[0]})
            self.assertEqual(r.status_code,200)
        # Incomplete recovery did not lock the original account.
        self.assertEqual(self.client.get("/api/state").status_code,200)
        new=pyotp.TOTP(r.json["key"])
        res=self.verify(b,new.now())
        self.assertEqual(len(res.json["codes"]),8)
        self.assertEqual(self.verify(a,"123456").status_code,410)
        self.assertEqual(self.client.get("/api/state").status_code,401)
        self.first(a)
        self.assertEqual(a.post("/api/auth/enroll",json={"code":self.codes[0]}).status_code,400)
        self.assertEqual(a.post("/api/auth/enroll",json={"code":self.codes[1]}).status_code,400)

    def test_password_reauth_rotation(self):
        self.login()
        old=self.client.get_cookie("arch_secure").value
        other=app.test_client()
        self.first(other)
        now=int(time.time())+60
        with patch("time.time",return_value=now):
            kv=dict(op="password",password="test-only",newPassword="my-very-long-new-test-password")
            self.assertEqual(self.post("security",code="invalid",**kv).status_code,400)
            self.assertEqual(self.post("security",code=self.otp.at(now),**kv).status_code,200)
            self.assertNotEqual(old,self.client.get_cookie("arch_secure").value)
            self.assertEqual(self.verify(other,self.otp.at(now)).status_code,410)
            self.assertEqual(self.first(other).status_code,401)
            self.assertEqual(other.post("/api/login",json={"username":"owner","password":kv["newPassword"]}).json["step"],"otp")

    def test_fail_closed(self):
        app.config["AUTH_KEY"]=""
        self.assertEqual(self.first(self.client).status_code,503)

    def test_shared_budget_calendar(self):
        with sqlite3.connect(self.db) as db:
            db.row_factory=sqlite3.Row
            boundary=int(security.datetime(2026,4,1,tzinfo=security.CHINA).timestamp())
            db.executemany("insert into ai_requests values (?,?,0,1)",[("a",boundary-2),("b",boundary)])
            with app.app_context():
                self.assertEqual(security.usage(db,boundary)["month"],1)
                self.assertEqual(security.usage(db,boundary+86400)["day"],0)
