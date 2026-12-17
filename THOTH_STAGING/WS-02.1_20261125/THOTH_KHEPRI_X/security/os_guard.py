import subprocess
import time
from typing import Dict, List, Tuple

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit, get_connection

# Strict Allowlist: action_name -> (argv list, permission level)
ALLOWED_OS_ACTIONS: Dict[str, Tuple[List[str], int]] = {
    "uptime": (["uptime"], 1),
    "kernel_info": (["uname", "-a"], 1),
    "memory_info": (["free", "-m"], 1),
    "disk_info": (["df", "-h", "."], 1),
    "device_model": (["getprop", "ro.product.model"], 1),
    "battery_check": (["dumpsys", "battery"], 2),
}


def execute_guarded_os_action(
    action_name: str,
    control: SovereignFounderControl,
    actor: str = "Khepri-OS-Operator",
    nonce: str = "",
    signature: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> dict:
    if action_name not in ALLOWED_OS_ACTIONS:
        append_audit(
            actor=actor,
            action=f"SECURITY_ALERT:DISALLOWED_OS_ACTION:{action_name}",
            risk_level=5,
            payload_summary="Blocked non-allowlisted command",
            db_path=db_path,
        )
        raise PermissionError(f"OS action '{action_name}' is not in the Zero-Trust allowlist.")

    argv, risk_level = ALLOWED_OS_ACTIONS[action_name]
    audit_hash = control.authorize_action(
        actor=actor,
        action_name=f"OS:{action_name}",
        risk_level=risk_level,
        nonce=nonce,
        signature=signature,
        payload_summary=" ".join(argv),
    )

    try:
        res = subprocess.run(
            argv,
            shell=False,
            capture_output=True,
            text=True,
            timeout=4,
        )
        ok = res.returncode == 0
        output = (res.stdout if ok else res.stderr).strip()[:500]
    except Exception as exc:
        ok = False
        output = str(exc)[:300]

    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO os_action_logs (action_type, command, output, timestamp) VALUES (?, ?, ?, ?)",
            (action_name, " ".join(argv), output, time.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
    finally:
        conn.close()

    return {"ok": ok, "action": action_name, "output": output, "audit_hash": audit_hash}
