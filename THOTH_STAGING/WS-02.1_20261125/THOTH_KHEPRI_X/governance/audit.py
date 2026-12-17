import hashlib
import os
import sqlite3
import time
from pathlib import Path

DEFAULT_DB_PATH = "THOTH_KHEPRI_X/data/db/thoth_core.db"


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS system_state ("
            "key TEXT PRIMARY KEY, value TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS telemetry_logs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, cpu_usage REAL, "
            "ram_usage_mb REAL, active_agent_count INTEGER)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS task_queue ("
            "task_id INTEGER PRIMARY KEY AUTOINCREMENT, agent_name TEXT, task_payload TEXT, status TEXT)"
        )
        cols = [r[1] for r in cur.execute("PRAGMA table_info(merkle_audit_log)").fetchall()]
        if cols and ("prev_hash" not in cols or "risk_level" not in cols):
            legacy_name = f"merkle_audit_log_legacy_{int(time.time())}"
            cur.execute(f"ALTER TABLE merkle_audit_log RENAME TO {legacy_name}")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS merkle_audit_log ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, "
            "actor TEXT NOT NULL, action TEXT NOT NULL, risk_level INTEGER NOT NULL DEFAULT 1, "
            "prev_hash TEXT NOT NULL, hash_signature TEXT NOT NULL, payload_summary TEXT DEFAULT '')"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS approval_requests ("
            "request_id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, "
            "actor TEXT NOT NULL, action_name TEXT NOT NULL, risk_level INTEGER NOT NULL, "
            "nonce TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'PENDING', reason TEXT DEFAULT '')"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS agent_memory ("
            "memory_id INTEGER PRIMARY KEY AUTOINCREMENT, agent_name TEXT, knowledge_key TEXT, "
            "content TEXT, timestamp TEXT)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS os_action_logs ("
            "action_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT, command TEXT, "
            "output TEXT, timestamp TEXT)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS mcts_reasoning_logs ("
            "mcts_id INTEGER PRIMARY KEY AUTOINCREMENT, goal TEXT, best_action TEXT, "
            "confidence REAL, iterations INTEGER, timestamp TEXT)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS active_dream_logs ("
            "dream_id INTEGER PRIMARY KEY AUTOINCREMENT, agent_name TEXT, synthesized_insight TEXT, "
            "compression_ratio REAL, timestamp TEXT)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS swarm_auction_logs ("
            "auction_id INTEGER PRIMARY KEY AUTOINCREMENT, task_payload TEXT, winning_agent TEXT, "
            "bid_score REAL, participants_count INTEGER, timestamp TEXT)"
        )
        conn.commit()
    finally:
        conn.close()


def _compute_entry_hash(
    prev_hash: str,
    timestamp: str,
    actor: str,
    action: str,
    risk_level: int,
    payload_summary: str,
) -> str:
    raw = f"{prev_hash}|{timestamp}|{actor}|{action}|LVL{risk_level}|{payload_summary}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def append_audit(
    actor: str,
    action: str,
    risk_level: int = 1,
    payload_summary: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> str:
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE;")
        cur = conn.cursor()
        row = cur.execute(
            "SELECT hash_signature FROM merkle_audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev_hash = row[0] if row else ("0" * 64)
        entry_hash = _compute_entry_hash(
            prev_hash, timestamp, actor, action, risk_level, payload_summary
        )
        cur.execute(
            "INSERT INTO merkle_audit_log "
            "(timestamp, actor, action, risk_level, prev_hash, hash_signature, payload_summary) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (timestamp, actor, action, int(risk_level), prev_hash, entry_hash, payload_summary),
        )
        conn.commit()
        return entry_hash
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def verify_merkle_chain(db_path: str = DEFAULT_DB_PATH):
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, timestamp, actor, action, risk_level, prev_hash, hash_signature, payload_summary "
            "FROM merkle_audit_log ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return True, 0, "genesis_empty_root", None

    expected_prev = "0" * 64
    for row in rows:
        row_id, ts, actor, action, risk_level, prev_hash, stored_hash, summary = row
        if prev_hash != expected_prev:
            return False, len(rows), stored_hash, f"Broken prev_hash at id={row_id}"
        recomputed = _compute_entry_hash(prev_hash, ts, actor, action, risk_level, summary or "")
        if recomputed != stored_hash:
            return False, len(rows), stored_hash, f"Tampered record at id={row_id}"
        expected_prev = stored_hash

    return True, len(rows), expected_prev, None


def is_kill_switch_active(db_path: str = DEFAULT_DB_PATH) -> bool:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT value FROM system_state WHERE key = 'kill_switch'"
        ).fetchone()
        return bool(row and row[0] == "ACTIVE")
    finally:
        conn.close()


def set_kill_switch(active: bool, actor: str, reason: str = "", db_path: str = DEFAULT_DB_PATH) -> None:
    state = "ACTIVE" if active else "ARMED"
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO system_state (key, value, updated_at) VALUES ('kill_switch', ?, CURRENT_TIMESTAMP) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP",
            (state,),
        )
        conn.commit()
    finally:
        conn.close()
    append_audit(
        actor=actor,
        action=f"KILL_SWITCH_{state}",
        risk_level=6,
        payload_summary=reason,
        db_path=db_path,
    )
