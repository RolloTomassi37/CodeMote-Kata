"""Run with python tests/nginx_entries.py on Linux. Uses only loopback and a temporary DB."""
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import pyotp
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import test_api  # noqa: E402

UPSTREAM = "study.example.org:8443"
ALIAS = "kata.example.net"


class EntryTest(unittest.TestCase):
    def setUp(self):
        fixture = test_api.ApiTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        app = test_api.app
        app.config["LOCAL"] = False
        server = make_server("127.0.0.1", 0, app)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        maps = (ROOT / "deploy/arch-studio-map.conf").read_text()
        maps = maps.replace('# "192.0.2.10|', '"127.0.0.2|')
        location = (ROOT / "deploy/arch-studio.conf").read_text()
        location = location.replace("127.0.0.1:8421", f"127.0.0.1:{server.server_port}")
        (folder / "nginx.conf").write_text(f"""
daemon off;
master_process off;
pid nginx.pid;
events {{}}
http {{
    access_log off;
    client_body_temp_path body;
    proxy_temp_path proxy;
    fastcgi_temp_path fastcgi;
    uwsgi_temp_path uwsgi;
    scgi_temp_path scgi;
    {maps}
    server {{
        listen 127.0.0.1:{self.port};
        {location}
    }}
}}
""")
        proc = subprocess.Popen(["nginx", "-p", str(folder), "-c", "nginx.conf", "-e", "stderr"])
        self.addCleanup(proc.wait, timeout=5)
        self.addCleanup(proc.terminate)
        for _ in range(100):
            if proc.poll() is not None:
                self.fail("nginx failed to start")
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=1):
                    return
            except ConnectionRefusedError:
                time.sleep(0.02)
        self.fail("nginx did not start listening")

    def call(self, public, endpoint, payload=None, cookie="", *, status=200,
             origin=None, host=UPSTREAM, site="same-origin"):
        alias = public == ALIAS
        peer = "127.0.0.2" if alias else "127.0.0.1"
        headers = {"Host": host, "Origin": "https://" + (origin or public),
                   "Sec-Fetch-Site": site, "Content-Type": "application/json",
                   "X-Study-Account": "owner", "Cookie": cookie,
                   "X-Forwarded-Host": ALIAS, "X-Forwarded-For": "127.0.0.2", "X-Real-IP": "127.0.0.2"}
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5, source_address=(peer, 0))
        try:
            body = None if payload is None else json.dumps(payload)
            conn.request("GET" if body is None else "POST", "/arch/api/" + endpoint, body, headers)
            response = conn.getresponse()
            self.assertEqual(response.status, status, (public, endpoint))
            self.assertIn("no-store", response.headers["Cache-Control"])
            cookies = SimpleCookie()
            for value in response.headers.get_all("Set-Cookie", []):
                cookies.load(value)
            for c in cookies.values():
                self.assertEqual(c["path"], "/" if alias else "/arch/")
                self.assertFalse(c["domain"])
                self.assertTrue(c["secure"] and c["httponly"])
                self.assertEqual(c["samesite"], "Strict")
            return json.loads(response.read()), cookies
        finally:
            conn.close()

    def test_origins(self):
        for public, other in [(ALIAS, UPSTREAM), (UPSTREAM, ALIAS)]:
            self.call(public, "login", {}, origin=other, status=403)
            self.call(public, "login", {}, origin="outside.example", status=403)
            self.call(public, "login", {}, site="cross-site", status=403)
        self.call(ALIAS, "login", {}, host="study.example.org", status=403)

    def test_sessions(self):
        sessions = {}
        for public in [ALIAS, UPSTREAM]:
            info, cookies = self.call(public, "login", {"username": "owner", "password": "test-only"})
            step = "arch_step=" + cookies["arch_step"].value
            self.call(public, "state", cookie=step, status=401)
            if public == ALIAS:
                self.assertEqual(info["step"], "setup")
                setup, _ = self.call(public, "auth/enroll", {"code": "SETUP"}, step)
                otp = pyotp.TOTP(setup["key"])
            else:
                self.assertEqual(info["step"], "otp")
            code = otp.at(time.time() + (0 if public == ALIAS else 30))
            _, cookies = self.call(public, "auth/verify", {"code": code}, step)
            self.assertEqual(cookies["arch_step"]["max-age"], "0")
            sessions[public] = "arch_secure=" + cookies["arch_secure"].value
        self.call(ALIAS, "draft", {"qid": "q2", "text": "shared"}, sessions[ALIAS])
        for public in sessions:
            data, _ = self.call(public, "state", cookie=sessions[public])
            self.assertEqual(data["drafts"]["q2"], "shared")
            _, gone = self.call(public, "logout", {}, sessions[public])
            for key in ("arch_step", "arch_secure"):
                self.assertEqual(gone[key]["max-age"], "0")
            self.call(public, "state", cookie=sessions[public], status=401)


if __name__ == "__main__":
    unittest.main()
