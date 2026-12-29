"""Internal accounts. Only the shared question catalog is independent of a learner."""
import re
import time

NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    display_name TEXT NOT NULL, department TEXT NOT NULL DEFAULT '', position TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL, setup_hash TEXT, factor BLOB, last_step INTEGER NOT NULL DEFAULT -1,
    paused INTEGER NOT NULL DEFAULT 0, must_change INTEGER NOT NULL DEFAULT 0,
    invite_until INTEGER, created INTEGER NOT NULL, activated INTEGER, last_login INTEGER,
    CHECK((factor IS NULL) != (setup_hash IS NULL)),
    CHECK(must_change = 0 OR (factor IS NULL AND invite_until IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS auth_pending (
    digest TEXT PRIMARY KEY, expires INTEGER NOT NULL, remember INTEGER NOT NULL,
    candidate BLOB, tries INTEGER NOT NULL DEFAULT 0, new_hash TEXT,
    user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS backup_codes (
    digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS auth_sessions (
    digest TEXT PRIMARY KEY, issued INTEGER NOT NULL, expires INTEGER NOT NULL,
    device TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS auth_limits (bucket TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS auth_bucket ON auth_limits(bucket,ts);
CREATE TABLE IF NOT EXISTS ai_requests (
    id TEXT PRIMARY KEY, ts INTEGER NOT NULL, running INTEGER NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS ai_period ON ai_requests(ts,user_id);
CREATE TABLE IF NOT EXISTS attempts (
    id TEXT NOT NULL, qid TEXT NOT NULL REFERENCES questions(id), created INTEGER NOT NULL,
    kind TEXT NOT NULL, score REAL, answer TEXT NOT NULL, confidence TEXT NOT NULL,
    reason TEXT NOT NULL, duration INTEGER NOT NULL, fingerprint TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id), PRIMARY KEY(user_id,id)
);
CREATE INDEX IF NOT EXISTS learner_question ON attempts(user_id,qid,created);
CREATE TABLE IF NOT EXISTS favorites (
    qid TEXT NOT NULL REFERENCES questions(id), user_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY(user_id,qid)
);
CREATE TABLE IF NOT EXISTS drafts (
    qid TEXT NOT NULL REFERENCES questions(id), text TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id), PRIMARY KEY(user_id,qid)
);
CREATE TABLE IF NOT EXISTS chronicle_reviews (
    event TEXT NOT NULL, level INTEGER NOT NULL, due TEXT NOT NULL, revision INTEGER NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id), PRIMARY KEY(user_id,event)
);
"""

# Explicit columns also protect the migration from unexpected legacy column order.
LEGACY = {
    "attempts": "id,qid,created,kind,score,answer,confidence,reason,duration,fingerprint",
    "drafts": "qid,text",
    "favorites": "qid",
    "chronicle_reviews": "event,level,due,revision",
    "auth_sessions": "digest,issued,expires,device",
    "backup_codes": "digest",
    "ai_requests": "id,ts,running",
}


def check_name(name):
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("账号以英文字母开头，限 32 位，可用数字、点、下划线和短横线。")
    return name


def check_hashes(password_hash, setup_hash):
    if not password_hash.startswith("scrypt:") or not re.fullmatch("[0-9a-f]{64}", setup_hash):
        raise ValueError("账号配置格式无效")


def invite(db, username, password_hash, setup_hash, invite_until):
    """Requires a write transaction. Nobody can register through a public endpoint."""
    check_name(username)
    check_hashes(password_hash, setup_hash)
    if not db.execute("SELECT 1 FROM users WHERE id=1").fetchone():
        raise ValueError("请先初始化管理员账号。")
    if type(invite_until) is not int or invite_until <= time.time():
        raise ValueError("请生成新的有效邀请码。")
    db.execute("""INSERT INTO users(username,display_name,password_hash,setup_hash,must_change,
                                     invite_until,created) VALUES(?,?,?,?,1,?,?)""",
               (username, username, password_hash, setup_hash, invite_until, int(time.time())))


def install(db, owner_name="owner", members=()):
    """Migrate in one transaction, without reading private rows into Python or changing IDs."""
    check_name(owner_name)
    if db.in_transaction:
        raise RuntimeError("账号迁移须在独立事务中执行")
    db.execute("PRAGMA foreign_keys=ON")
    with db:
        db.execute("BEGIN IMMEDIATE")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        legacy = "owner" in tables
        if legacy and "users" in tables:
            raise ValueError("账号表状态不明确，请先核对数据库。")
        existing = [name for name in LEGACY if name in tables] if legacy else []
        for table in existing:
            db.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
        if legacy and "auth_pending" in tables:
            # A partial password/OTP challenge must never cross the change of identity model.
            db.execute("DROP TABLE auth_pending")
        for statement in SCHEMA.split(";"):
            if statement.strip():
                db.execute(statement)
        if legacy:
            db.execute("""INSERT INTO users(id,username,display_name,password_hash,setup_hash,
                                            factor,last_step,paused,created)
                          SELECT id,?,?,password_hash,setup_hash,factor,last_step,paused,? FROM owner""",
                       (owner_name, owner_name, int(time.time())))
            for table in existing:
                cols = LEGACY[table]
                db.execute(f"INSERT INTO {table} ({cols},user_id) "
                           f"SELECT {cols},1 FROM old_{table} ORDER BY rowid")
                if db.execute(f"SELECT {cols} FROM old_{table} EXCEPT SELECT {cols} FROM {table}").fetchone():
                    raise ValueError("学习记录迁移核对失败")
                db.execute(f"DROP TABLE old_{table}")
            db.execute("DROP TABLE owner")
        for member in members:
            invite(db, **member)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("数据库关联检查失败")
