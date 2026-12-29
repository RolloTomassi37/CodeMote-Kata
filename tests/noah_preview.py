"""Run as a separate process, as the preview owns its Flask app."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import secrets
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import noah_local as preview

with TemporaryDirectory() as work:
    key = secrets.token_urlsafe()
    app = preview.setup(
        18748, Path(work), key, preview.ROOT / "examples/demo.json", "/* fixture */"
    )
    client = app.test_client()
    base = "http://127.0.0.1:18748"

    def post(path, payload, origin=base):
        return client.post(
            path, base_url=base, headers={"Origin": origin, "X-Study-Account":"demo"}, json=payload
        )

    def get(path):
        return client.get(path, base_url=base)

    assert client.get("/noah/", base_url="http://example.invalid").status_code == 403
    assert get("/api/state").status_code == 401
    assert get("/api/noah-art.js").status_code == 401
    assert post("/api/coach", {}).status_code == 401
    assert post("/preview/access", {"ticket": "invalid"}).status_code == 403
    assert (
        post("/preview/access", {"ticket": key}, "https://example.invalid").status_code
        == 403
    )
    assert post("/preview/access", {"ticket": key}).status_code == 200
    assert get("/api/noah-art.js").status_code == 200
    assert post("/api/security", {"op": "resume"}).status_code == 403
    assert post("/api/noah-budget", {"op": "pause"}).status_code == 200
    assert get("/api/state").json["usage"]["paused"]
    assert post("/api/noah-budget", {"op": "resume"}).status_code == 200
    qid = get("/api/state").json["questions"][0]["id"]
    q = get("/api/question/" + qid).json
    payload = {"id": str(uuid.uuid4()), "qid": qid, "answer": q["answer"]}
    assert post("/api/attempt", payload).json["score"] == 1
    assert post("/api/attempt", payload).status_code == 200
    assert len(get("/api/state").json["attempts"]) == 1
    with (
        patch.object(
            preview.studio,
            "configured_provider",
            return_value=("unused", "fixture", "unused"),
        ),
        patch.object(preview.studio, "ai_coaching", side_effect=OSError) as call,
    ):
        hint = {"qid": qid, "message": "只给提示，不要直接给出答案。给我一点提示"}
        r = post("/api/coach", hint).json
        assert r["mode"] == "local" and "参考选项" not in r["reply"]
        assert get("/api/state").json["usage"]["day"] == 1
        post("/api/noah-budget", {"op": "pause"})
        post("/api/coach", hint)
        assert call.call_count == 1
    print("Local access, quota, fallback and attempts OK")
