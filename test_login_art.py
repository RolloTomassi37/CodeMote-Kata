"""Only the owner can provision login artwork, even if someone knows its URL."""
from pathlib import Path
import unittest
from unittest.mock import patch

from app import app
import test_members


class LoginArtTest(unittest.TestCase):
    persist = test_members.MemberTests.persist
    post = test_members.MemberTests.post
    login = test_members.MemberTests.login
    activate = test_members.MemberTests.activate
    invited = test_members.MemberTests.invited

    def setUp(self):
        test_members.MemberTests.setUp(self)
        self.path = Path(self.db).parent / "art"
        self.path.mkdir()
        config = patch.dict(app.config, TESTING=True, LOGIN_ART_DIR=str(self.path))
        config.start()
        self.addCleanup(config.stop)

    def test_guest_and_member_cannot_download(self):
        for name in ("rose.mp4", "rose.jpg"):
            (self.path / name).write_bytes(b"example")
        other = self.activate()[0]
        for name in ("list.json", "rose.mp4", "rose.jpg"):
            self.assertEqual(self.client.get("/api/login-art/" + name).status_code, 401)
            self.assertEqual(other.get("/api/login-art/" + name).status_code, 403)
            self.assertEqual(other.get("/login-art/" + name).status_code, 404)

    def test_disabled(self):
        self.login()
        app.config["LOGIN_ART_DIR"] = None
        self.assertEqual(self.client.get("/api/login-art/list.json").json, {"clips": []})
        self.assertEqual(self.client.get("/api/login-art/rose.mp4").status_code, 404)

    def test_allowlist_and_range(self):
        self.login()
        for name in ("rose.mp4", "rose.jpg", "tide.mp4", "wind.jpg", "other.mp4",
                     "rose.js", "index.json", "rose.moc3", "studio.sqlite3"):
            (self.path / name).write_bytes(b"abcdefghij")
        self.assertEqual(self.client.get("/api/login-art/list.json").json, {"clips": ["rose"]})
        for file in ("tide.mp4", "wind.jpg", "other.mp4", "rose.js", "index.json",
                     "rose.moc3", "studio.sqlite3", "../app.py"):
            with self.subTest(file=file):
                self.assertEqual(self.client.get("/api/login-art/" + file).status_code, 404)
        with self.client.get("/api/login-art/rose.mp4", headers={"Range": "bytes=1-3"}) as response:
            self.assertEqual(response.status_code, 206)
            self.assertEqual(response.headers["Content-Range"], "bytes 1-3/10")
            self.assertEqual(response.mimetype, "video/mp4")
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertEqual(response.data, b"bcd")
        with self.client.get("/api/login-art/rose.jpg") as response:
            self.assertEqual(response.mimetype, "image/jpeg")
            self.assertNotIn("Set-Cookie", response.headers)
