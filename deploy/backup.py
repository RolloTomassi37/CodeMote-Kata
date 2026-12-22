"""Run as archstudy on the server. Back up with SQLite's online backup API."""
import os
from pathlib import Path
import sqlite3
from datetime import datetime, timezone
os.umask(0o077)
base = Path('/var/lib/arch-studio')
dest = base / 'backups'
dest.mkdir(exist_ok=True,mode=0o700)
target = dest / datetime.now(timezone.utc).strftime('study-%Y%m%d.sqlite')
tmp = target.with_suffix('.partial')
src = sqlite3.connect(f"file:{base}/studio.sqlite3?mode=ro", uri=True)
with sqlite3.connect(tmp) as out:
    src.backup(out)
    if out.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
        raise ValueError('Bad backup')
out.close()
src.close()
os.replace(tmp,target)
for old in sorted(dest.glob('study-????????.sqlite'))[:-7]:
    old.unlink()
