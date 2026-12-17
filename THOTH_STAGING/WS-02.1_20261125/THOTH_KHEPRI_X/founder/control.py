import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path

from THOTH_KHEPRI_X.governance.audit import (
    DEFAULT_DB_PATH,
    append_audit,
    get_connection,
    is_kill_switch_active,
    set_kill_switch,
)

DEFAULT_KEY_PATH = "THOTH_KHEPRI_X/security/.founder_key"

PERMISSION_LEVELS = {
    1: "OBSERVE",
    2: "ANALYZE",
    3: "PREPARE_ACTION",
    4: "REVERSIBLE_ACTION",
    5: "SENSITIVE_ACTION_APPROVAL_REQUIRED",
    6: "SYSTEM_CRITICAL_EXPLICIT_FOUNDER_APPROVAL",
}


def ensure_founder_key(key_path: str = DEFAULT_KEY_PATH) -> bytes:
    path = Path(key_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        secret_hex = secrets.token_hex(32)
        path.write_text(secret_hex, encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return bytes.fromhex(path.read_text(encoding="utf-8").strip())


class SovereignFounderControl:
    """LAYER 01 / MODULE 01: Sovereign Founder Control with HMAC-SHA256 & Kill Switch."""

    def __init__(
        self,
        founder_id: str = "FOUNDER_ALPHA_01",
        db_path: str = DEFAULT_DB_PATH,
        key_path: str = DEFAULT_KEY_PATH,
    ):
        self.founder_id = founder_id
        self.db_path = db_path
        self.key_path = key_path

    def sign_action(self, action_name: str, risk_level: int, nonce: str) -> str:
        key = ensure_founder_key(self.key_path)
        msg = f"{self.founder_id}:{action_name}:LVL{int(risk_level)}:{nonce}".encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()

    def verify_signature(self, action_name: str, risk_level: int, nonce: str, signature: str) -> bool:
        if not signature or not nonce:
            return False
        expected = self.sign_action(action_name, risk_level, nonce)
        return hmac.compare_digest(expected, signature.strip())

    def _record_pending_approval(self, actor: str, action_name: str, risk_level: int, nonce: str, reason: str) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "INSERT INTO approval_requests (timestamp, actor, action_name, risk_level, nonce, status, reason) "
                "VALUES (?, ?, ?, ?, ?, 'PENDING', ?)",
                (time.strftime("%Y-%m-%d %H:%M:%S"), actor, action_name, int(risk_level), nonce, reason),
            )
            conn.commit()
        finally:
            conn.close()

    def authorize_action(
        self,
        actor: str,
        action_name: str,
        risk_level: int,
        nonce: str = "",
        signature: str = "",
        payload_summary: str = "",
    ) -> str:
        if risk_level not in PERMISSION_LEVELS:
            raise ValueError(f"Invalid permission level: {risk_level}")

        if is_kill_switch_active(self.db_path):
            append_audit(
                actor=actor,
                action=f"BLOCKED_BY_KILL_SWITCH:{action_name}",
                risk_level=risk_level,
                payload_summary=payload_summary,
                db_path=self.db_path,
            )
            raise PermissionError(f"[KILL SWITCH ACTIVE] Action '{action_name}' halted.")

        if risk_level >= 5:
            if not self.verify_signature(action_name, risk_level, nonce, signature):
                req_nonce = nonce or secrets.token_hex(8)
                self._record_pending_approval(
                    actor, action_name, risk_level, req_nonce, "Missing or invalid Founder HMAC signature"
                )
                append_audit(
                    actor=actor,
                    action=f"SECURITY_ALERT:UNAPPROVED_{action_name}",
                    risk_level=risk_level,
                    payload_summary=f"nonce={req_nonce} {payload_summary}".strip(),
                    db_path=self.db_path,
                )
                raise PermissionError(
                    f"[SECURITY ALERT] Action '{action_name}' (LVL{risk_level}) requires valid Founder approval."
                )

        return append_audit(
            actor=actor,
            action=f"AUTHORIZED:{action_name}",
            risk_level=risk_level,
            payload_summary=payload_summary,
            db_path=self.db_path,
        )

    def trigger_kill_switch(self, reason: str = "Founder emergency halt") -> None:
        set_kill_switch(True, actor=self.founder_id, reason=reason, db_path=self.db_path)

    def release_kill_switch(self, nonce: str, signature: str, reason: str = "Founder resumed") -> None:
        if not self.verify_signature("RELEASE_KILL_SWITCH", 6, nonce, signature):
            append_audit(
                actor=self.founder_id,
                action="SECURITY_ALERT:INVALID_KILL_SWITCH_RELEASE",
                risk_level=6,
                payload_summary=reason,
                db_path=self.db_path,
            )
            raise PermissionError("Invalid Founder signature to release Kill Switch.")
        set_kill_switch(False, actor=self.founder_id, reason=reason, db_path=self.db_path)
