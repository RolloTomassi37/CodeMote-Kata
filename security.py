"""Authentication and provider quotas for one private study account."""
import base64
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import os
import re
import secrets
import time

from cryptography.fernet import Fernet
from flask import current_app, g, jsonify, request
import pyotp
import qrcode
from qrcode.image.svg import SvgPathImage
from werkzeug.security import check_password_hash, generate_password_hash


COOKIE = "arch_secure"
PENDING = "arch_step"
CHALLENGE_AGE = 600
WINDOW = 300
CHINA = timezone(timedelta(hours=8))
SCHEMA = """
CREATE TABLE IF NOT EXISTS owner (
    id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL,
    setup_hash TEXT, factor BLOB, last_step INTEGER NOT NULL DEFAULT -1,
    paused INTEGER NOT NULL DEFAULT 0, CHECK((factor IS NULL) != (setup_hash IS NULL))
);
CREATE TABLE IF NOT EXISTS auth_pending (
    digest TEXT PRIMARY KEY, expires INTEGER NOT NULL, remember INTEGER NOT NULL,
    candidate BLOB, tries INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS backup_codes (digest TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS auth_sessions (
    digest TEXT PRIMARY KEY, issued INTEGER NOT NULL, expires INTEGER NOT NULL,
    device TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_limits (bucket TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS auth_bucket ON auth_limits(bucket,ts);
CREATE TABLE IF NOT EXISTS ai_requests (
    id TEXT PRIMARY KEY, ts INTEGER NOT NULL, running INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ai_time ON ai_requests(ts);
"""


def normalize(value):
    return value.upper().replace("-", "").replace(" ", "").strip() if value.isascii() else ""


def random_code():
    raw = base64.b32encode(secrets.token_bytes(15)).decode()
    return "-".join(raw[i:i + 4] for i in range(0, len(raw), 4))


def fingerprint(value):
    return hashlib.sha256(normalize(value).encode()).hexdigest()


def digest(purpose, value):
    return hmac.new(current_app.config["AUTH_KEY"].encode(), (purpose + "/" + value).encode(),
                    hashlib.sha256).hexdigest()


def cookie_options():
    local = current_app.config["LOCAL"]
    return dict(path="/" if local else "/arch/", secure=not local, httponly=True, samesite="Strict")


def cookie_id(cookie):
    return digest(cookie, request.cookies.get(cookie, ""))


def client_ip():
    ip = request.remote_addr or "unknown"
    if ip in {"127.0.0.1", "::1"}:
        ip = request.headers.get("X-Real-IP", ip)[:64]
    return digest("ip", ip)


def device():
    agent = request.user_agent.string
    return next((name for marker, name in [
        ("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
        ("Windows", "Windows"), ("Macintosh", "Mac / iPad"), ("Linux", "Linux")
    ] if marker in agent), "浏览器")


def deny(message, status=400):
    return jsonify(error=message), status


def once(db, kind, by_ip, total, now):
    """Charge attempts before expensive verification. Caller holds the write transaction."""
    db.execute("DELETE FROM auth_limits WHERE ts<=?", (now - WINDOW,))
    bucket = kind + "/" + client_ip()
    if (db.execute("SELECT count(*) FROM auth_limits WHERE bucket=?", (bucket,)).fetchone()[0] >= by_ip
            or db.execute("SELECT count(*) FROM auth_limits WHERE bucket=?", (kind,)).fetchone()[0] >= total):
        return False
    db.executemany("INSERT INTO auth_limits VALUES (?,?)", [(bucket, now), (kind, now)])
    return True


def success(db, kind):
    db.execute("DELETE FROM auth_limits WHERE bucket=?", (kind + "/" + client_ip(),))


def limited():
    return deny("尝试次数较多，请在 5 分钟后重试。", 429)


def protect(db):
    if not current_app.config["AUTH_KEY"]:
        return deny("尚未完成安全配置，请联系管理员。", 503)
    if request.endpoint in {"login", "enroll", "verify"}:
        return None
    g.session_id = cookie_id(COOKIE)
    if not valid_session(db):
        return deny("请先登录", 401)


def valid_session(db):
    return db.execute("SELECT 1 FROM auth_sessions WHERE digest=? AND expires>?",
                      (g.session_id, int(time.time()))).fetchone() is not None


def challenge(db, now):
    row = db.execute("SELECT * FROM auth_pending WHERE digest=? AND expires>? AND tries<5",
                     (cookie_id(PENDING), now)).fetchone()
    if row:
        db.execute("UPDATE auth_pending SET tries=tries+1 WHERE digest=?", (row["digest"],))
    return row


def expired():
    return deny("本次登录已过期或尝试次数过多，请重新输入密码。", 410)


def issue(db, now, remember, codes=None):
    token = secrets.token_urlsafe(32)
    ttl = (7 * 86400) if remember else (12 * 3600)
    db.execute("DELETE FROM auth_sessions WHERE expires<=? OR digest=?", (now, cookie_id(COOKIE)))
    db.execute("INSERT INTO auth_sessions VALUES (?,?,?,?)",
               (digest(COOKIE, token), now, now + ttl, device()))
    db.execute("DELETE FROM auth_pending WHERE digest=?", (cookie_id(PENDING),))
    response = jsonify(ok=True, codes=codes or [])
    options = cookie_options()
    response.set_cookie(COOKIE, token, max_age=ttl, **options)
    for legacy in [PENDING, "arch_session", "arch_preview", "arch_tutor_device"]:
        response.delete_cookie(legacy, **options)
    return response


def register_factor(db, row):
    # Only an encrypted candidate persists between displaying a QR and confirming the phone.
    secret = pyotp.random_base32()
    uri = pyotp.TOTP(secret).provisioning_uri(name="owner", issuer_name="Arch Studio")
    svg = qrcode.make(uri, image_factory=SvgPathImage, border=4).to_string()
    encrypted = Fernet(current_app.config["AUTH_KEY"]).encrypt(secret.encode())
    db.execute("UPDATE auth_pending SET candidate=?, tries=0 WHERE digest=?", (encrypted, row["digest"]))
    return jsonify(step="bind", key=secret, qr="data:image/svg+xml;base64," + base64.b64encode(svg).decode())


def valid_step(encrypted, code, now, previous):
    if not encrypted or not re.fullmatch(r"[0-9]{6}", code):
        return None
    secret = Fernet(current_app.config["AUTH_KEY"]).decrypt(encrypted).decode()
    otp = pyotp.TOTP(secret)
    for step in [now // 30, now // 30 - 1, now // 30 + 1]:
        if step > previous and otp.verify(code, for_time=step * 30):
            return step
    return None


def replace_codes(db):
    codes = [random_code() for _ in range(8)]
    db.execute("DELETE FROM backup_codes")
    db.executemany("INSERT INTO backup_codes VALUES (?)", [(fingerprint(code),) for code in codes])
    return codes


def get_owner(db):
    return db.execute("SELECT * FROM owner WHERE id=1").fetchone()


def revoke(db):
    db.execute("DELETE FROM auth_sessions")
    db.execute("DELETE FROM auth_pending")


def usage(db, now=None):
    now = int(time.time()) if now is None else now
    day = datetime.fromtimestamp(now, CHINA).replace(hour=0, minute=0, second=0, microsecond=0)
    start = int(day.replace(day=1).timestamp())
    daily = int(day.timestamp())
    row = db.execute("""SELECT count(*), count(CASE WHEN ts>=? THEN 1 END)
                        FROM ai_requests WHERE ts>=?""", (daily, start)).fetchone()
    cfg = current_app.config
    return dict(paused=bool(get_owner(db)["paused"]), day=row[1], month=row[0],
                daily=cfg["DAILY"], monthly=cfg["MONTHLY"], rpm=cfg["RPM"])


def reserve(db):
    # One shared budget across IPs, devices and workers. Never retry a possibly billed call.
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not valid_session(db):
            return None, "登录已过期，请重新登录。"
        now = int(time.time())
        db.execute("DELETE FROM ai_requests WHERE ts<?", (now - 35 * 86400,))
        stats = usage(db, now)
        if stats["paused"]:
            return None, "已暂停 AI 调用。"
        if stats["month"] >= stats["monthly"]:
            return None, "本月 AI 请求已达上限。"
        if stats["day"] >= stats["daily"]:
            return None, "今日 AI 请求已达上限。"
        if db.execute("SELECT count(*) FROM ai_requests WHERE ts>?", (now - 60,)).fetchone()[0] >= stats["rpm"]:
            return None, "请求较频繁，请稍后再试。"
        if db.execute("SELECT 1 FROM ai_requests WHERE running=1 AND ts>?", (now - 120,)).fetchone():
            return None, "已有一个问题正在回答，请稍后再试。"
        uid = secrets.token_hex(16)
        db.execute("INSERT INTO ai_requests VALUES (?,?,1)", (uid, now))
        return uid, None


def finish(db, uid):
    with db:
        db.execute("UPDATE ai_requests SET running=0 WHERE id=?", (uid,))


def install(app, get_db, field):
    app.config.update(AUTH_KEY=os.getenv("ARCH_AUTH_KEY", ""), RPM=int(os.getenv("ARCH_RPM", "6")),
                      DAILY=int(os.getenv("ARCH_DAILY", "40")), MONTHLY=int(os.getenv("ARCH_MONTHLY", "600")))

    @app.post("/api/login")
    def login():
        db = get_db()
        password = field("password", 512)
        now = int(time.time())
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not once(db, "password", 8, 80, now):
                return limited()
            account = get_owner(db)
        if not account or not check_password_hash(account["password_hash"], password):
            return deny("密码不正确，请重试。", 401)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if account["password_hash"] != get_owner(db)["password_hash"]:
                return expired()
            success(db, "password")
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM auth_pending WHERE expires<=? OR digest=?", (now, cookie_id(PENDING)))
            db.execute("INSERT INTO auth_pending(digest,expires,remember) VALUES (?,?,?)",
                       (digest(PENDING, token), now + CHALLENGE_AGE, g.payload.get("remember") is True))
            response = jsonify(step="otp" if get_owner(db)["factor"] else "setup")
            response.set_cookie(PENDING, token, max_age=CHALLENGE_AGE, **cookie_options())
            return response

    @app.post("/api/auth/enroll")
    def enroll():
        db, now = get_db(), int(time.time())
        code = fingerprint(field("code", 96))
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = challenge(db, now)
            if not row:
                return expired()
            if not once(db, "enroll", 6, 15, now):
                return limited()
            account = get_owner(db)
            if account["factor"]:
                matched = db.execute("SELECT 1 FROM backup_codes WHERE digest=?", (code,)).fetchone()
            else:
                matched = hmac.compare_digest(account["setup_hash"], code)
            if not matched:
                return deny("设置码或恢复码不正确，请检查后重试。")
            # Recovery is committed only once a new factor works. Competing challenges
            # and all old recovery codes are invalidated in the same transaction.
            success(db, "enroll")
            return register_factor(db, row)

    @app.post("/api/auth/verify")
    def verify():
        db, now = get_db(), int(time.time())
        code = field("code", 16).strip()
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = challenge(db, now)
            if not row:
                return expired()
            if not once(db, "otp", 8, 15, now):
                return limited()
            account = get_owner(db)
            candidate = row["candidate"]
            step = valid_step(candidate or account["factor"], code, now,
                              -1 if candidate else account["last_step"])
            if step is None:
                return deny("动态码无效或已使用，请等下一组新码。请确认手机已自动校时。")
            codes = None
            if candidate:
                db.execute("UPDATE owner SET factor=?,setup_hash=NULL", (candidate,))
                revoke(db)
                codes = replace_codes(db)
            db.execute("UPDATE owner SET last_step=?", (step,))
            success(db, "otp")
            return issue(db, now, row["remember"], codes)

    @app.post("/api/logout")
    def logout():
        db = get_db()
        with db:
            db.execute("DELETE FROM auth_sessions WHERE digest=?", (g.session_id,))
            db.execute("DELETE FROM auth_pending WHERE digest=?", (cookie_id(PENDING),))
        response = jsonify(ok=True)
        for name in (COOKIE, PENDING):
            response.delete_cookie(name, **cookie_options())
        return response

    @app.get("/api/security")
    def security_state():
        db = get_db()
        rows = db.execute("""SELECT device, issued, expires, digest=? AS current FROM auth_sessions
                           WHERE expires>? ORDER BY current DESC,issued DESC""", (g.session_id, int(time.time())))
        return jsonify(usage=usage(db), sessions=[dict(r) for r in rows])

    @app.post("/api/security")
    def security_change():
        op = field("op", 20)
        db = get_db()
        now = int(time.time())
        if op not in ("pause", "resume", "others", "password", "codes"):
            return deny("操作无效")
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not valid_session(db):
                return deny("请先登录", 401)
            if op == "pause":
                db.execute("UPDATE owner SET paused=1")
                return jsonify(ok=True)
            if not once(db, "otp", 8, 15, now):
                return limited()
            account = get_owner(db)
            if not check_password_hash(account["password_hash"], field("password", 512)):
                return deny("请检查当前密码和动态码。")
            step = valid_step(account["factor"], field("code", 16).strip(), now, account["last_step"])
            if step is None:
                return deny("请检查当前密码并使用未使用过的新动态码。")
            if op == "password":
                password = field("newPassword", 256)
                if len(password.strip()) < 15 or password == g.payload["password"]:
                    return deny("请使用至少 15 个字符且与原密码不同的新密码。")
                db.execute("UPDATE owner SET password_hash=?", (generate_password_hash(password),))
            db.execute("UPDATE owner SET last_step=?", (step,))
            success(db, "otp")
            if op == "resume":
                db.execute("UPDATE owner SET paused=0")
            else:
                db.execute("DELETE FROM auth_sessions WHERE digest<>?", (g.session_id,))
                db.execute("DELETE FROM auth_pending")
            if op == "codes":
                return jsonify(ok=True, codes=replace_codes(db))
            if op == "password":
                return issue(db, now, False)
            return jsonify(ok=True)
