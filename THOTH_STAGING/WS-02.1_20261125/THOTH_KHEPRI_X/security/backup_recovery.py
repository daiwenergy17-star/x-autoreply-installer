import hashlib
import sqlite3
import time
from pathlib import Path

from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def create_verified_snapshot(
    db_path: str = DEFAULT_DB_PATH,
    backup_dir: str = "THOTH_KHEPRI_X/backups",
) -> dict:
    src = Path(db_path)
    if not src.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")

    bdir = Path(backup_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    dest = bdir / f"thoth_snapshot_{ts}.db"

    src_conn = sqlite3.connect(f"file:{src.resolve()}?mode=ro", uri=True, timeout=15.0)
    dst_conn = sqlite3.connect(str(dest), timeout=15.0)
    try:
        src_conn.backup(dst_conn)
        integrity = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        dst_conn.close()
        src_conn.close()

    if integrity != "ok":
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"Snapshot integrity failed: {integrity}")

    digest = sha256_path(dest)
    return {"snapshot_path": str(dest), "integrity": integrity, "sha256": digest, "size_bytes": dest.stat().st_size}
