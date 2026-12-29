"""Local-only 2006 study worktree. Never register these routes in production."""

import base64
import json
import logging
import os
from pathlib import Path
import secrets
import sys
import time
import threading
import webbrowser
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private"
sys.path[:0] = [str(ROOT), str(PRIVATE / "deps")]
from cryptography.fernet import Fernet
from flask import Response, abort, request
from werkzeug.serving import make_server
import app as studio
import security


def b64(data):
    return base64.b64encode(data).decode("ascii")


def prepare_art(source, core):
    with zipfile.ZipFile(source) as z:
        assert (
            len(z.infolist()) < 32
            and sum(f.file_size for f in z.infolist()) < 5_000_000
            and not z.testzip()
        )
        cfg = json.loads(z.read("model.model.json"))
        assert cfg["model"] == "model.moc" and cfg["textures"] == [
            "model.512/texture_00.png",
            "model.512/texture_01.png",
        ]
        model = b64(z.read(cfg["model"]))
        textures = ["data:image/png;base64," + b64(z.read(t)) for t in cfg["textures"]]
        tracks = {}
        for name in ["normal", "happy", "shy", "embarrass", "sad", "angry"]:
            lines = z.read("motions/" + name + ".mtn").decode().splitlines()
            channels = {
                k: [float(x) for x in v.split(",")]
                for l in lines
                if l.startswith("PARAM_")
                for k, v in [l.split("=")]
            }
            frames = max(map(len, channels.values()))
            assert (
                all(len(v) in (1, frames) for v in channels.values())
                and "$fps=30" in lines
            )
            assert all(l.endswith("=1") for l in lines if l.startswith("VISIBLE:"))
            tracks[name] = {"frames": frames, "channels": channels}
    assets = json.dumps(
        dict(model=model, textures=textures, tracks=tracks),
        separators=(",", ":"),
        allow_nan=False,
    )

    return core.read_text(encoding="utf-8") + "\n;const pack=" + assets + ";\n"


def setup(port, directory, key, bank, art):
    db_path = directory / "noah-preview.sqlite3"
    studio.import_bank(bank, db_path)
    with studio.connect(db_path) as db:
        # A local profile for quotas only. No production passwords or OTP records.
        db.execute(
            "INSERT OR IGNORE INTO users(id,username,display_name,password_hash,setup_hash,created) VALUES(1,'demo','demo','!',?,0)",
            (secrets.token_hex(32),),
        )
        db.execute("DELETE FROM auth_sessions")
    db.close()
    app = studio.app
    security.COOKIE = "noah_preview_" + str(port)
    app.config.update(
        DATABASE=str(db_path),
        AUTH_KEY=Fernet.generate_key().decode(),
        LOCAL=True,
        NOAH_PREVIEW=True,
        DAILY=12,
        MONTHLY=120,
        RPM=3,
    )
    host = "127.0.0.1:" + str(port)
    origin = "http://" + host
    expires = time.monotonic() + 12 * 3600

    @app.before_request
    def preview_guard():
        if request.host != host or request.remote_addr != "127.0.0.1":
            abort(403)
        if request.method == "POST" and request.headers.get("Origin") != origin:
            abort(403)
        if request.path.startswith(("/api/login", "/api/auth/")):
            abort(403)
        if request.method == "POST" and request.path == "/api/security":
            abort(403)

    @app.post("/api/noah-budget")
    def budget():
        op = studio.field("op", 8)
        if op not in ("pause", "resume"):
            abort(400)
        with studio.get_db() as connection:
            connection.execute(
                "UPDATE users SET paused=? WHERE id=1", (int(op == "pause"),)
            )
        return {"ok": True}

    @app.after_request
    def local_headers(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/noah/"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
            )
        return response

    @app.post("/preview/access")
    def enter():
        if time.monotonic() > expires or not request.is_json:
            abort(403)
        data = request.get_json(silent=True)
        value = data.get("ticket") if isinstance(data, dict) else None
        if not isinstance(value, str) or not secrets.compare_digest(
            value.encode(), key.encode()
        ):
            abort(403)
        db = studio.get_db()
        with db:
            return security.issue(db, 1, int(time.time()), False)

    @app.get("/api/noah-art.js")
    def render_asset():
        return Response(art, mimetype="application/javascript")

    @app.get("/noah/")
    def room():
        return studio.static_page("noah/index.html")

    @app.get("/preview/status")
    def health():
        return {"version": "noah-local-1", "valid": time.monotonic() < expires}

    return app


def main():
    import importlib.util
    import urllib.request

    port = 18746
    directory = PRIVATE
    if "--check" in sys.argv:
        port = 18747
        directory = PRIVATE / "check"
    directory.mkdir(exist_ok=True)
    launcher = directory / "打开2006私教.html"
    origin = f"http://127.0.0.1:{port}"
    if launcher.is_file():
        try:
            with urllib.request.urlopen(origin + "/preview/status", timeout=1) as r:
                if json.load(r) == {"valid": True, "version": "noah-local-1"}:
                    if "--open" in sys.argv:
                        webbrowser.open(launcher.as_uri())
                    return
        except (OSError, ValueError):
            pass
    config = PRIVATE / "provider.py"
    if config.is_file():
        spec = importlib.util.spec_from_file_location("noah_provider", config)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        base, secret = module.connect()
        os.environ.update(
            ARCH_AI_BASE_URL=base, ARCH_AI_KEY=secret, ARCH_AI_MODEL="gpt-6.3-astra"
        )
    if not studio.configured_provider():
        raise SystemExit("Missing provider for local preview")
    art = prepare_art(PRIVATE / "assets/2006.zip", PRIVATE / "assets/live2d.min.js")
    key = secrets.token_urlsafe(36)
    app = setup(port, directory, key, PRIVATE / "bank.json", art)
    logging.getLogger("werkzeug").disabled = True
    server = make_server("127.0.0.1", port, app, threaded=True)
    # The fragment stays out of HTTP logs. It is exchanged for an HttpOnly
    # cookie at the local origin and cleared immediately from browser history.
    launcher.write_text(
        '<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
        '<title>架构自习室</title><script>location.replace("'
        + origin
        + "/noah/#"
        + key
        + '")</script>',
        encoding="utf-8",
    )
    if "--open" in sys.argv:
        # Avoid passing provider settings to a browser process.
        env_key = os.environ.pop("ARCH_AI_KEY", None)
        try:
            webbrowser.open(launcher.as_uri())
        finally:
            if env_key:
                os.environ["ARCH_AI_KEY"] = env_key
    timer = threading.Timer(12 * 3600, server.shutdown)
    timer.daemon = True
    timer.start()
    try:
        server.serve_forever()
    finally:
        timer.cancel()
        server.server_close()


if __name__ == "__main__":
    main()
