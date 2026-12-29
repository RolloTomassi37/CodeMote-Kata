"""Offline administration. No public registration, no password on the command line."""
import argparse
from contextlib import closing
from getpass import getpass
from pathlib import Path
import sqlite3
import time

from werkzeug.security import generate_password_hash
import accounts
import security


def connect(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True, timeout=12)


def provision(path, password_hash, setup_hash, reset=False, username="owner"):
    accounts.check_name(username)
    accounts.check_hashes(password_hash, setup_hash)
    with closing(connect(path)) as db:
        accounts.install(db, username)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if security.get_user(db, 1) and not reset:
                raise ValueError("已有管理员账号，不重复初始化")
            security.revoke(db, 1)
            db.execute("DELETE FROM backup_codes WHERE user_id=1")
            db.execute("""INSERT INTO users(id,username,display_name,password_hash,setup_hash,created)
                       VALUES(1,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,
                       setup_hash=excluded.setup_hash,factor=NULL,last_step=-1,paused=1,activated=NULL""",
                       (username, username, password_hash, setup_hash, int(time.time())))


def renew(db, username, setup_hash, deadline):
    row = db.execute("SELECT id FROM users WHERE username=? AND must_change=1 AND factor IS NULL",
                     (username,)).fetchone()
    if not row:
        raise ValueError("只能重新邀请未激活的账号")
    security.revoke(db, row[0])
    db.execute("UPDATE users SET setup_hash=?,invite_until=? WHERE id=?", (setup_hash, deadline, row[0]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["init", "reset-owner", "migrate", "invite", "renew"])
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--username")
    args = parser.parse_args()
    if args.operation in ("migrate", "invite", "renew") and not args.username:
        parser.error("请使用 --username 指定账号")
    name = accounts.check_name(args.username or "owner")
    if args.operation == "migrate":
        with closing(connect(args.db)) as db:
            accounts.install(db, name)
        print("数据库已升级")
        raise SystemExit
    setup = security.random_code()
    hashed = security.fingerprint(setup)
    if args.operation != "renew":
        password = getpass("新密码或临时登录密码: ")
        minimum = 6 if args.operation == "invite" else 15
        if len(password.strip()) < minimum or len(password) > 256 or password != getpass("再次输入: "):
            parser.error(f"至少需要 {minimum} 个字符，且两次输入须一致")
        password_hash = generate_password_hash(password)
    if args.operation in ("invite", "renew"):
        with closing(connect(args.db)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.execute("BEGIN IMMEDIATE")
                deadline = int(time.time()) + 7 * 86400
                if args.operation == "invite":
                    accounts.invite(db, name, password_hash, hashed, deadline)
                else:
                    renew(db, name, hashed, deadline)
        print("仅限本人首次激活，七天内有效。")
    else:
        provision(args.db, password_hash, hashed, reset=args.operation == "reset-owner", username=name)
        print("仅用于首次绑定，请单独保存设置码。")
    print(setup)
