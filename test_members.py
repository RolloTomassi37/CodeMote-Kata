"""Multi-user regression tests with ephemeral, synthetic learners and no external AI calls."""
from contextlib import closing
import os
import sqlite3
import time
import unittest
from unittest.mock import patch
import uuid

import pyotp
from werkzeug.security import generate_password_hash

import accounts
import app as studio
import manage
import security
import test_api

TEMP_HASH = generate_password_hash("test-temporary", method="scrypt:1024:8:1")
NEW = "another-long-passphrase"


class MemberTests(unittest.TestCase):
    setUp = test_api.ApiTest.setUp
    persist = test_api.ApiTest.persist
    post = test_api.ApiTest.post
    login = test_api.ApiTest.login
    state = test_api.ApiTest.state

    def invited(self, name="student"):
        code = security.random_code()
        with closing(studio.connect(self.db)) as db, db:
            accounts.invite(db, name, TEMP_HASH, security.fingerprint(code), int(time.time())+600)
        client = studio.app.test_client()
        client.environ_base["HTTP_X_STUDY_ACCOUNT"] = name
        r = client.post("/api/login", json=dict(username=name.upper(), password="test-temporary"))
        self.assertEqual(r.json, {"step": "activate"})
        return client, code

    def activate(self, name="student"):
        client, token = self.invited(name)
        response = client.post("/api/auth/enroll", json=dict(code=token, newPassword=NEW))
        self.assertEqual(response.status_code, 200)
        totp = pyotp.TOTP(response.json["key"])
        codes = client.post("/api/auth/verify", json=dict(code=totp.now())).json["codes"]
        self.assertEqual(len(codes), 8)
        return client, totp, codes

    def test_invitation_is_bound_single_use_and_atomic(self):
        self.login()
        a, key = self.invited()
        b, _ = self.invited("other")
        for client, body in [(b, dict(code=key, newPassword=NEW)), (a, dict(code=key)),
                             (a, dict(code=key, newPassword="short"))]:
            self.assertEqual(client.post("/api/auth/enroll", json=body).status_code, 400)
        for url in ("state", "security", "chronicle", "question/q1"):
            self.assertEqual(a.get("/api/"+url).status_code, 401)
        self.assertEqual(a.post("/api/coach", json={"message":"test"}).status_code, 401)
        otp = pyotp.TOTP(a.post("/api/auth/enroll", json=dict(code=key, newPassword=NEW)).json["key"])
        self.assertEqual(a.post("/api/auth/verify", json={"code":"bad"}).status_code, 400)
        pending = studio.app.test_client()
        init = dict(username="student", password="test-temporary")
        self.assertEqual(pending.post("/api/login", json=init).json["step"], "activate")
        self.assertEqual(a.post("/api/auth/verify", json={"code":otp.now()}).status_code, 200)
        self.assertEqual(pending.post("/api/auth/enroll", json=dict(code=key, newPassword=NEW)).status_code, 410)
        self.assertEqual(pending.post("/api/login", json=init).status_code, 401)
        self.assertEqual(pending.post("/api/login", json=dict(username="student", password=NEW)).json["step"], "otp")
        self.assertEqual(pending.post("/api/auth/enroll", json=dict(code=key)).status_code, 400)
        self.assertEqual(pending.post("/api/auth/enroll", json=dict(code=self.codes[0])).status_code, 400)
        self.assertEqual(self.client.get("/api/state").status_code, 200)
        with closing(studio.connect(self.db)) as db:
            row = db.execute("SELECT * FROM users WHERE username='student'").fetchone()
            self.assertIsNone(row["setup_hash"])
            self.assertFalse(row["must_change"])
            self.assertNotEqual(row["password_hash"], TEMP_HASH)

    def test_expired_and_replaced_invites(self):
        a, key = self.invited()
        with closing(studio.connect(self.db)) as db, db:
            manage.renew(db, "student", security.fingerprint("REPLACED"), int(time.time())+60)
        self.assertEqual(a.post("/api/auth/enroll", json=dict(code=key, newPassword=NEW)).status_code, 410)
        init = dict(username="student", password="test-temporary")
        a.post("/api/login", json=init)
        self.assertEqual(a.post("/api/auth/enroll", json=dict(code=key, newPassword=NEW)).status_code, 400)
        new = a.post("/api/auth/enroll", json=dict(code="REPLACED", newPassword=NEW))
        otp = pyotp.TOTP(new.json["key"])
        with patch("time.time", return_value=time.time()+120):
            self.assertEqual(a.post("/api/auth/verify", json={"code":otp.now()}).status_code, 410)
            self.assertEqual(a.post("/api/login", json=init).status_code, 410)

    def test_data_follows_account_and_isolation(self):
        self.login()
        a, otp, _ = self.activate()
        key = str(uuid.uuid4())
        self.post("attempt", id=key, qid="q1", answer="A")
        self.post("draft", qid="q2", text="original")
        self.post("favorite", qid="q1", active=True)
        self.post("chronicle", event="path-tx", known=False, revision=0)
        before = self.state()
        empty = a.get("/api/state").json
        self.assertEqual([empty[k] for k in ("attempts", "drafts", "favorites")], [[], {}, []])
        self.assertEqual(a.get("/api/chronicle").json["reviews"], {})
        self.assertEqual(a.post("/api/reason", json=dict(id=key,reason="replace")).status_code, 404)
        for endpoint, body in [
            ("attempt", dict(id=key, qid="q1", answer="B", user_id=1)),
            ("draft", dict(qid="q2", text="my-note")),
            ("favorite", dict(qid="q1", active=False)),
            ("favorite", dict(qid="q3", active=True)),
            ("chronicle", dict(event="path-tx", known=True, revision=0))]:
            self.assertEqual(a.post("/api/"+endpoint, json=body).status_code, 200)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.client.get("/api/chronicle").json["reviews"]["path-tx"]["level"], 0)
        self.persist()
        other = studio.app.test_client()
        now = int(time.time())+40
        with patch("time.time", return_value=now):
            other.post("/api/login", json=dict(username="student", password=NEW))
            self.assertEqual(other.post("/api/auth/verify", json=dict(code=otp.at(now))).status_code, 200)
            synced = other.get("/api/state").json
            self.assertEqual(synced["attempts"][0]["answer"], "B")
            self.assertEqual(synced["attempts"][0]["score"], 1)
            self.assertEqual(synced["drafts"], {"q2": "my-note"})
            self.assertEqual(synced["favorites"], ["q3"])
            self.assertEqual(other.get("/api/chronicle").json["reviews"]["path-tx"]["level"], 1)
            self.assertEqual(len(other.get("/api/security").json["sessions"]), 2)
            self.assertEqual(len(self.client.get("/api/security").json["sessions"]), 1)
            self.assertEqual(other.post("/api/draft", headers={"X-Study-Account":"owner"},
                                        json=dict(qid="q2", text="old tab")).status_code, 401)
            self.assertEqual(other.post("/api/draft", json=dict(qid="q2", text="missing")).status_code, 401)
            self.assertEqual(other.get("/api/state").json["drafts"]["q2"], "my-note")

    def test_usage_directory_and_admin_controls(self):
        self.login()
        a, _, _ = self.activate()
        self.assertEqual(a.post("/api/security", json=dict(op="pause")).status_code, 403)
        self.assertEqual(a.post("/api/security", json=dict(op="resume")).status_code, 403)
        data = a.post("/api/profile", json=dict(displayName="Student", position="dev",
                                                department="group", admin=True, username="owner")).json
        self.assertFalse(data["profile"]["admin"])
        self.assertEqual(data["profile"]["username"], "student")
        self.assertEqual(a.get("/api/state").json["profile"]["department"], "group")
        self.assertNotIn("members", a.get("/api/security").json)
        studio.app.config["DAILY"] = 2
        with patch.dict(os.environ, ARCH_AI_BASE_URL="https://ai.invalid", ARCH_AI_MODEL="model",
                        ARCH_AI_KEY="dummy-key"), patch("app.ai_coaching", return_value="ok") as model:
            self.assertEqual(self.post("coach",message="first").json["mode"], "ai")
            self.assertEqual(a.post("/api/coach",json=dict(message="second")).json["mode"], "ai")
            self.assertEqual(a.post("/api/coach",json=dict(message="third")).json["mode"], "local")
            self.assertEqual(model.call_count, 2)
        admin = self.client.get("/api/security").json
        self.assertEqual(admin["usage"]["day"], 2)
        self.assertEqual(admin["usage"]["personalDay"], 1)
        self.assertEqual(a.get("/api/security").json["usage"]["personalMonth"], 1)
        self.assertEqual([m["day"] for m in admin["members"]], [1,1])
        self.assertEqual(admin["members"][1]["position"], "dev")
        for field in ("attempts", "factor", "password_hash", "setup_hash", "last_step", "digest"):
            self.assertNotIn(field, str(admin["members"]))

    def test_recovery_does_not_revoke_another_account(self):
        self.login()
        a, _, codes = self.activate()
        b = studio.app.test_client()
        b.post("/api/login",json=dict(username="student",password=NEW))
        setup = b.post("/api/auth/enroll", json=dict(code=codes[0])).json
        self.assertEqual(b.post("/api/auth/verify",json=dict(code=pyotp.TOTP(setup["key"]).now())).status_code,200)
        self.assertEqual(a.get("/api/state").status_code,401)
        self.assertEqual(self.client.get("/api/state").status_code,200)
        self.assertEqual(self.post("login", username="owner",password="test-only").status_code, 200)
        self.assertEqual(self.post("auth/enroll",code=self.codes[0]).status_code,200)

    def test_migration_rollback_then_preservation(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE questions(id TEXT PRIMARY KEY);
                INSERT INTO questions VALUES('q');
                CREATE TABLE owner(id INTEGER PRIMARY KEY, password_hash,setup_hash,factor,last_step,paused);
                INSERT INTO owner VALUES(1,'hash',NULL,'factor',23,1);
                CREATE TABLE drafts(qid TEXT PRIMARY KEY,text);
                INSERT INTO drafts VALUES('q','draft');
                CREATE TABLE favorites(qid TEXT PRIMARY KEY);
                INSERT INTO favorites VALUES('q');
                CREATE TABLE attempts(id TEXT PRIMARY KEY, qid, created, kind, score, answer, confidence,
                                      reason, duration, fingerprint);
                INSERT INTO attempts VALUES('a','q',2,'choice',1,'A','sure','',3,'fp');
                CREATE TABLE auth_sessions(digest TEXT PRIMARY KEY,issued,expires,device);
                INSERT INTO auth_sessions VALUES('fake',1,99,'device');
                CREATE TABLE ai_requests(id TEXT PRIMARY KEY,ts,running);
                INSERT INTO ai_requests VALUES('ai',100,0);
                CREATE TABLE backup_codes(digest TEXT PRIMARY KEY);
                INSERT INTO backup_codes VALUES('backup');
                CREATE TABLE chronicle_reviews(event TEXT PRIMARY KEY,level,due,revision);
                INSERT INTO chronicle_reviews VALUES('saam',2,'2026-01-01',3);
            """)
            member = dict(username="student", password_hash=TEMP_HASH, setup_hash=security.fingerprint("token"),
                          invite_until=int(time.time())+60)
            with self.assertRaises(sqlite3.IntegrityError):
                accounts.install(db, "admin", [member,member])
            self.assertEqual(db.execute("SELECT last_step FROM owner").fetchone()[0],23)
            accounts.install(db, "admin", [member])
            accounts.install(db)
            self.assertEqual(db.execute("SELECT username,password_hash,factor,last_step,paused FROM users "
                                        "WHERE id=1").fetchone(), ("admin","hash","factor",23,1))
            for path in accounts.LEGACY:
                self.assertEqual(db.execute(f"SELECT user_id FROM {path}").fetchall(), [(1,)])
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
