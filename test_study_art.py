"""Confirm that the owner-only renderer never turns private/ into a public asset tree."""
from pathlib import Path
import unittest
from unittest.mock import patch

import test_members
import study_art
from app import app


class StudyArtTests(unittest.TestCase):
    persist = test_members.MemberTests.persist
    post = test_members.MemberTests.post
    login = test_members.MemberTests.login
    activate = test_members.MemberTests.activate
    invited = test_members.MemberTests.invited

    def setUp(self):
        test_members.MemberTests.setUp(self)
        self.path = Path(self.db).parent / "art"
        config = patch.dict(app.config, STUDY_ART_DIR=str(self.path))
        config.start()
        self.addCleanup(config.stop)
        for name in study_art.FILES:
            file = self.path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b'{"ok":true}' + b' ' * 1600)

    def test_access(self):
        other = self.activate()[0]
        self.assertNotIn("studyArt", other.get("/api/state").json)
        for name in ("vendor/core.js", "rose/model3.json", "tide/portrait.jpg",
                     "wind/model.moc3", "wind/motions/mail.motion3.json"):
            with self.subTest(name=name):
                path = "/api/study-art/" + name
                self.assertEqual(self.client.get(path).status_code, 401)
                self.assertEqual(other.get(path).status_code, 403)
                self.assertEqual(other.get("/study-art/" + name).status_code, 404)
        self.login()
        self.assertEqual(self.client.get("/api/state").json["studyArt"], list(study_art.SKINS))
        self.assertNotIn("studyArt", self.client.get("/api/state?light=1").json)
        self.assertEqual(self.client.get("/api/study-art/rose/model3.json",
                                        headers={"X-Study-Account": "student"}).status_code, 401)
        self.post("logout")
        self.assertEqual(self.client.get("/api/study-art/wind/model.moc3").status_code, 401)

    def test_asset_types_and_allowlist(self):
        self.login()
        for path, mime in (("vendor/pixi-csp.js", "text/javascript"),
                           ("rose/model.moc3", "application/octet-stream"),
                           ("rose/motions/mail.motion3.json", "application/json"),
                           ("rose/textures/texture_00.png", "image/png")):
            with self.subTest(path=path), self.client.get("/api/study-art/" + path,
                    headers={"Accept-Encoding": "gzip"}) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, mime)
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
                if response.is_json:
                    self.assertTrue(response.json["ok"])
        for name in ("vendor/extra.js", "wind/unseen.json", "rose/motions/extra.motion3.json"):
            (self.path / name).write_text("private")
            self.assertEqual(self.client.get("/api/study-art/" + name).status_code, 404)
        self.assertEqual(self.client.get("/api/study-art/rose/../wind/model.moc3").status_code, 404)

    def test_partial_bundle_and_absent_runtime(self):
        self.login()
        (self.path / "rose/motions/touch_head.motion3.json").unlink()
        self.assertEqual(self.client.get("/api/state").json["studyArt"], ["wind", "tide"])
        (self.path / "vendor/pixi.js").unlink()
        self.assertNotIn("studyArt", self.client.get("/api/state").json)
        app.config["STUDY_ART_DIR"] = None
        self.assertEqual(self.client.get("/api/study-art/tide/model.moc3").status_code, 404)
        self.assertEqual(self.client.get("/api/state").status_code, 200)

    def test_private_tutor_reader_coexists_with_owner_skins(self):
        with self.client.get("/portrait-motion.mjs") as script:
            self.assertEqual(script.mimetype, "text/javascript")
        folder = self.path / "reader"
        folder.mkdir()
        app.config["READER_DIR"] = folder
        for name in ("engine.js", "model.moc", "texture_00.png", "texture_01.png",
                     "texture_02.png", "texture_03.png", "reader.webm", "other.js"):
            (folder / name).write_bytes(b"sample")
        path = "/api/reader/"
        self.assertEqual(self.client.get(path + "engine.js").status_code, 401)
        other = self.activate()[0]
        self.login()
        owner = self.client.get("/api/state").json
        self.assertTrue(owner["studyReader"])
        self.assertEqual(owner["studyArt"], list(study_art.SKINS))
        self.assertNotIn("studyReader", self.client.get("/api/state?light=1").json)
        member = other.get("/api/state").json
        self.assertTrue(member["studyReader"])
        self.assertNotIn("studyArt", member)
        for name, mime in (("engine.js", "text/javascript"), ("model.moc", "application/octet-stream"),
                           ("texture_03.png", "image/png"), ("reader.webm", "video/webm")):
            with other.get(path + name) as response:
                self.assertEqual(response.data, b"sample")
                self.assertEqual(response.mimetype, mime)
                self.assertEqual(response.headers["Cache-Control"], "private, no-store")
        for name in ("other.js", "texture_04.png", "../bank.json", "unknown/model.moc"):
            self.assertEqual(self.client.get(path + name).status_code, 404)
        self.assertEqual(self.client.get("/private/reader/engine.js").status_code, 404)
        (folder / "reader.webm").unlink()
        self.assertTrue(self.client.get("/api/state").json["studyReader"])
        (folder / "texture_02.png").unlink()
        fallback = self.client.get("/api/state").json
        self.assertNotIn("studyReader", fallback)
        self.assertEqual(fallback["studyArt"], list(study_art.SKINS))
        (folder / "reader.webm").write_bytes(b"video")
        self.assertTrue(self.client.get("/api/state").json["studyReader"])
        self.post("logout")
        self.assertEqual(self.client.get(path + "engine.js").status_code, 401)
