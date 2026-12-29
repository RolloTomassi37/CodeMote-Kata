"""Authentication and provider quotas for internal study accounts."""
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
    row = db.execute("""SELECT u.* FROM auth_sessions s JOIN users u ON u.id=s.user_id
                        WHERE s.digest=? AND s.expires>?""", (g.session_id, int(time.time()))).fetchone()
    if not row:
        return deny("请先登录", 401)
    g.account, g.user_id = row, row["id"]
    # An old tab must not save one person's draft with another person's new cookie.
    # The header is only a precondition. It never determines whose records are accessed.
    expected = request.headers.get("X-Study-Account")
    if (expected is not None or request.method == "POST") and expected != row["username"]:
        return deny("登录账号已变更，请重新打开自习室。", 401)


def valid_session(db):
    return db.execute("SELECT 1 FROM auth_sessions WHERE digest=? AND user_id=? AND expires>?",
                      (g.session_id, g.user_id, int(time.time()))).fetchone() is not None


def challenge(db, now):
    row = db.execute("SELECT * FROM auth_pending WHERE digest=? AND expires>? AND tries<5",
                     (cookie_id(PENDING), now)).fetchone()
    if row:
        db.execute("UPDATE auth_pending SET tries=tries+1 WHERE digest=?", (row["digest"],))
    return row


def expired():
    return deny("本次登录已过期或尝试次数过多，请重新输入账号和密码。", 410)


def issue(db, user_id, now, remember, codes=None):
    token = secrets.token_urlsafe(32)
    ttl = (7 * 86400) if remember else (12 * 3600)
    db.execute("DELETE FROM auth_sessions WHERE expires<=? OR digest=?", (now, cookie_id(COOKIE)))
    db.execute("INSERT INTO auth_sessions VALUES (?,?,?,?,?)",
               (digest(COOKIE, token), now, now + ttl, device(), user_id))
    db.execute("UPDATE users SET last_login=? WHERE id=?", (now, user_id))
    db.execute("DELETE FROM auth_pending WHERE digest=?", (cookie_id(PENDING),))
    response = jsonify(ok=True, codes=codes or [])
    options = cookie_options()
    response.set_cookie(COOKIE, token, max_age=ttl, **options)
    for legacy in [PENDING, "arch_session", "arch_preview", "arch_tutor_device"]:
        response.delete_cookie(legacy, **options)
    return response


def register_factor(db, row, account, new_hash):
    secret = pyotp.random_base32()
    uri = pyotp.TOTP(secret).provisioning_uri(name=account["username"], issuer_name="Arch Studio")
    svg = qrcode.make(uri, image_factory=SvgPathImage, border=4).to_string()
    encrypted = Fernet(current_app.config["AUTH_KEY"]).encrypt(secret.encode())
    db.execute("UPDATE auth_pending SET candidate=?,new_hash=?,tries=0 WHERE digest=?",
               (encrypted, new_hash, row["digest"]))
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


def replace_codes(db, user_id):
    codes = [random_code() for _ in range(8)]
    db.execute("DELETE FROM backup_codes WHERE user_id=?", (user_id,))
    db.executemany("INSERT INTO backup_codes VALUES (?,?)", [(fingerprint(c), user_id) for c in codes])
    return codes


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def revoke(db, user_id):
    db.execute("DELETE FROM auth_sessions WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM auth_pending WHERE user_id=?", (user_id,))


def profile(row):
    return dict(username=row["username"], displayName=row["display_name"], department=row["department"],
                position=row["position"], admin=row["id"] == 1)


def periods(now):
    day = datetime.fromtimestamp(now, CHINA).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(day.replace(day=1).timestamp()), int(day.timestamp())


def usage(db, now=None):
    start, daily = periods(int(time.time()) if now is None else now)
    who = getattr(g, "user_id", None)
    row = db.execute("""SELECT count(*), count(CASE WHEN ts>=? THEN 1 END),
                        count(CASE WHEN user_id=? THEN 1 END),
                        count(CASE WHEN user_id=? AND ts>=? THEN 1 END)
                        FROM ai_requests WHERE ts>=?""", (daily, who, who, daily, start)).fetchone()
    cfg = current_app.config
    return dict(paused=bool(get_user(db, 1)["paused"]), day=row[1], month=row[0],
                personalDay=row[3], personalMonth=row[2],
                daily=cfg["DAILY"], monthly=cfg["MONTHLY"], rpm=cfg["RPM"])


def directory(db):
    # No learner answers, session details, credential fields or provider messages here.
    now = int(time.time())
    month, day = periods(now)
    rows = db.execute("""SELECT u.id,u.username,u.display_name,u.department,u.position,
                         u.invite_until,u.factor IS NOT NULL AS active,
                         count(a.id) AS monthly, count(CASE WHEN a.ts>=? THEN 1 END) AS daily
                         FROM users u LEFT JOIN ai_requests a ON u.id=a.user_id AND a.ts>=?
                         GROUP BY u.id ORDER BY u.id""", (day, month))
    return [dict(profile(r), day=r["daily"], month=r["monthly"],
                 status="已激活" if r["active"] else
                 "邀请已过期" if r["invite_until"] and now >= r["invite_until"] else "待激活")
            for r in rows]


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
        db.execute("INSERT INTO ai_requests VALUES (?,?,1,?)", (uid, now, g.user_id))
        return uid, None


def finish(db, uid):
    with db:
        db.execute("UPDATE ai_requests SET running=0 WHERE id=?", (uid,))


def install(app, get_db, field):
    app.config.update(AUTH_KEY=os.getenv("ARCH_AUTH_KEY", ""), RPM=int(os.getenv("ARCH_RPM", "6")),
                      DAILY=int(os.getenv("ARCH_DAILY", "40")), MONTHLY=int(os.getenv("ARCH_MONTHLY", "600")))

    # Equal-cost rejection for unrecognised internal usernames.
    dummy_hash = generate_password_hash(secrets.token_urlsafe(32))

    @app.post("/api/login")
    def login():
        db = get_db()
        name = field("username", 32).strip()
        password = field("password", 512)
        now = int(time.time())
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not once(db, "password", 8, 80, now):
                return limited()
            account = db.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
        if not check_password_hash(account["password_hash"] if account else dummy_hash, password) or not account:
            return deny("账号或密码不正确，请重试。", 401)
        with db:
            db.execute("BEGIN IMMEDIATE")
            current = get_user(db, account["id"])
            if not current or current["password_hash"] != account["password_hash"]:
                return expired()
            if current["must_change"] and now >= current["invite_until"]:
                return deny("邀请已过期，请联系管理员重新邀请。", 410)
            success(db, "password")
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM auth_pending WHERE expires<=? OR digest=?", (now, cookie_id(PENDING)))
            db.execute("INSERT INTO auth_pending(digest,expires,remember,user_id) VALUES (?,?,?,?)",
                       (digest(PENDING, token), now + CHALLENGE_AGE, g.payload.get("remember") is True,
                        current["id"]))
            response = jsonify(step="activate" if current["must_change"] else
                               "otp" if current["factor"] else "setup")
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
            if not once(db, "enroll", 6, 30, now):
                return limited()
            account = get_user(db, row["user_id"])
            if account["factor"]:
                matched = db.execute("SELECT 1 FROM backup_codes WHERE digest=? AND user_id=?",
                                     (code, account["id"])).fetchone()
            else:
                matched = hmac.compare_digest(account["setup_hash"], code)
            if not matched:
                return deny("邀请码、设置码或恢复码不正确，请检查后重试。")
            new_hash = None
            if account["must_change"]:
                if now >= account["invite_until"]:
                    return expired()
                password = field("newPassword", 256, required=False)
                if len(password.strip()) < 15 or check_password_hash(account["password_hash"], password):
                    return deny("请使用至少 15 个字符且与初始密码不同的新密码。")
                new_hash = generate_password_hash(password)
            success(db, "enroll")
            return register_factor(db, row, account, new_hash)

    @app.post("/api/auth/verify")
    def verify():
        db, now = get_db(), int(time.time())
        code = field("code", 16).strip()
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = challenge(db, now)
            if not row:
                return expired()
            if not once(db, "otp", 8, 30, now):
                return limited()
            uid = row["user_id"]
            account = get_user(db, uid)
            candidate = row["candidate"]
            if account["must_change"] and (not candidate or not row["new_hash"] or now >= account["invite_until"]):
                return expired()
            step = valid_step(candidate or account["factor"], code, now,
                              -1 if candidate else account["last_step"])
            if step is None:
                return deny("动态码无效或已使用，请等下一组新码。请确认设备已自动校时。")
            codes = None
            if candidate:
                # Commit the invitation, new password, factor and session atomically.
                db.execute("""UPDATE users SET factor=?,setup_hash=NULL,invite_until=NULL,must_change=0,
                              password_hash=coalesce(?,password_hash),activated=coalesce(activated,?)
                              WHERE id=?""", (candidate, row["new_hash"], now, uid))
                revoke(db, uid)
                codes = replace_codes(db, uid)
            db.execute("UPDATE users SET last_step=? WHERE id=?", (step, uid))
            success(db, "otp")
            return issue(db, uid, now, row["remember"], codes)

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
                           WHERE user_id=? AND expires>? ORDER BY current DESC,issued DESC""",
                          (g.session_id, g.user_id, int(time.time())))
        data = dict(usage=usage(db), sessions=[dict(r) for r in rows], profile=profile(g.account))
        if g.user_id == 1:
            data["members"] = directory(db)
        return jsonify(data)

    @app.post("/api/profile")
    def edit_profile():
        fields = [field("displayName", 40).strip(), field("department", 60, required=False).strip(),
                  field("position", 60, required=False).strip()]
        if any(not v.isprintable() for v in fields):
            return deny("请检查资料中是否包含换行或控制字符。")
        db = get_db()
        with db:
            db.execute("UPDATE users SET display_name=?,department=?,position=? WHERE id=?",
                       (*fields, g.user_id))
        return jsonify(profile=profile(get_user(db, g.user_id)))

    @app.post("/api/security")
    def security_change():
        op = field("op", 20)
        db = get_db()
        now = int(time.time())
        if op in ("pause", "resume") and g.user_id != 1:
            return deny("只有管理员可以调整共享 AI 服务。", 403)
        if op not in ("pause", "resume", "others", "password", "codes"):
            return deny("操作无效")
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not valid_session(db):
                return deny("请先登录", 401)
            if op == "pause":
                db.execute("UPDATE users SET paused=1 WHERE id=1")
                return jsonify(ok=True)
            if not once(db, "otp", 8, 15, now):
                return limited()
            account = get_user(db, g.user_id)
            if not check_password_hash(account["password_hash"], field("password", 512)):
                return deny("请检查当前密码和动态码。")
            step = valid_step(account["factor"], field("code", 16).strip(), now, account["last_step"])
            if step is None:
                return deny("请检查当前密码并使用未使用过的新动态码。")
            if op == "password":
                password = field("newPassword", 256)
                if len(password.strip()) < 15 or password == g.payload["password"]:
                    return deny("请使用至少 15 个字符且与原密码不同的新密码。")
                db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), g.user_id))
            db.execute("UPDATE users SET last_step=? WHERE id=?", (step, g.user_id))
            success(db, "otp")
            if op == "resume":
                db.execute("UPDATE users SET paused=0 WHERE id=1")
            else:
                db.execute("DELETE FROM auth_sessions WHERE digest<>? AND user_id=?", (g.session_id, g.user_id))
                db.execute("DELETE FROM auth_pending WHERE user_id=?", (g.user_id,))
            if op == "codes":
                return jsonify(ok=True, codes=replace_codes(db, g.user_id))
            if op == "password":
                return issue(db, g.user_id, now, False)
            return jsonify(ok=True)
