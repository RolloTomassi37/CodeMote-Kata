"""Loopback-only practice preview. No production cookies, database or AI provider."""
import argparse
import logging
import os
import secrets
import threading
import urllib.request
import webbrowser

from noah_local import PRIVATE, ROOT, Response, make_server, setup


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    port = 18753 if args.check else 18752
    directory = PRIVATE / ("study-check" if args.check else "study-preview")
    directory.mkdir(exist_ok=True)
    origin = f"http://127.0.0.1:{port}"
    launcher = directory / "打开伴学.html"
    if args.open and launcher.is_file():
        try:
            with urllib.request.urlopen(origin + "/preview/study-status", timeout=1) as response:
                if response.read() == b"study-preview":
                    webbrowser.open(launcher.as_uri())
                    return
        except OSError:
            pass
    os.environ.pop("ARCH_AI_KEY", None)
    ticket = secrets.token_urlsafe(36)
    bank = PRIVATE / "bank.json"
    app = setup(port, directory, ticket, bank if bank.exists() else ROOT / "examples/demo.json", "")
    app.config.update(STUDY_ART_DIR=str(PRIVATE / "study-art"), LOGIN_ART_DIR=None, STUDY_PREVIEW=True)

    @app.after_request
    def csp(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
            "frame-ancestors 'none'; object-src 'none'; form-action 'self'; base-uri 'self'"
        )
        return response

    @app.get("/preview/study-status")
    def status():
        return "study-preview"

    @app.get("/preview/enter")
    def study_entry():
        return ('<!doctype html><meta charset="utf-8"><link rel="icon" href="/mark.svg">'
                '<title>本机伴学</title><body>正在打开本机伴学…<script src="./enter.js"></script>')

    @app.get("/preview/enter.js")
    def exchange():
        return Response("""
        const ticket=location.hash.slice(1)
        history.replaceState(null,'',location.pathname)
        fetch('/preview/access',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({ticket})}).then(r=>{
            if(!r.ok)throw Error()
            location.replace('/')
          }).catch(()=>{document.body.textContent='请重新运行伴学预览启动器。'})
        """, mimetype="text/javascript")

    logging.getLogger("werkzeug").disabled = True
    server = make_server("127.0.0.1", port, app, threaded=True)
    launcher.write_text(
        '<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
        f'<title>本机伴学</title><script>location.replace("{origin}/preview/enter#{ticket}")</script>',
        encoding="utf-8",
    )
    timer = threading.Timer(6 * 3600, server.shutdown)
    timer.daemon = True
    timer.start()
    if args.open:
        webbrowser.open(launcher.as_uri())
    try:
        server.serve_forever()
    finally:
        timer.cancel()
        server.server_close()


if __name__ == "__main__":
    main()
