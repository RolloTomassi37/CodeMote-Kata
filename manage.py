"""Provision this single account from the server console. Never accepts a password via argv."""
from getpass import getpass
import argparse
from pathlib import Path
import re
import sqlite3

from werkzeug.security import generate_password_hash
import security


def provision(path, password_hash, setup_hash, reset=False):
    if not re.fullmatch(r"[0-9a-f]{64}", setup_hash) or not password_hash.startswith("scrypt:"):
        raise ValueError("账号配置格式无效")
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True, timeout=12)
    try:
        db.executescript(security.SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if security.get_owner(db) and not reset:
                raise ValueError("已有私人账号，不重复初始化")
            security.revoke(db)
            db.execute("DELETE FROM backup_codes")
            db.execute("DELETE FROM auth_limits")
            db.execute("""INSERT INTO owner(id,password_hash,setup_hash) VALUES(1,?,?)
                       ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,
                       setup_hash=excluded.setup_hash, factor=NULL, last_step=-1, paused=1""",
                       (password_hash, setup_hash))
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone():
                db.execute("DELETE FROM sessions")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["init", "reset-owner"])
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    password = getpass("新的私人题库密码 (至少 15 位): ")
    if len(password.strip()) < 15 or len(password) > 256 or password != getpass("再次输入: "):
        parser.error("密码长度不符或两次输入不一致")
    setup = security.random_code()
    provision(args.db, generate_password_hash(password), security.fingerprint(setup),
              reset=args.operation == "reset-owner")
    print("仅用于首次绑定，请单独保存设置码。")
    print(setup)
