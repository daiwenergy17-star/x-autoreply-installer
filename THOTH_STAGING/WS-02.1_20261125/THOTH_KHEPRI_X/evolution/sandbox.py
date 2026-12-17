import hashlib
import py_compile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit, get_connection

PROTECTED_GOVERNANCE_PREFIXES = (
    "THOTH_KHEPRI_X/founder/",
    "THOTH_KHEPRI_X/governance/",
    "THOTH_KHEPRI_X/security/",
)


@dataclass
class EvolutionProposal:
    proposal_id: str
    target_path: str
    rationale: str
    candidate_code: str


class SelfEvolutionEngine:
    """MODULE 11 / SECTION 13: Controlled Self-Improvement with Isolated Sandbox & Founder Gate."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_tables()

    def _init_tables(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS evolution_proposals ("
                "proposal_id TEXT PRIMARY KEY, "
                "target_path TEXT NOT NULL, "
                "code_sha256 TEXT NOT NULL, "
                "sandbox_passed INTEGER NOT NULL DEFAULT 0, "
                "status TEXT NOT NULL, "
                "rationale TEXT NOT NULL, "
                "timestamp TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def evaluate_in_sandbox(self, proposal: EvolutionProposal) -> dict:
        norm = proposal.target_path.replace("\\", "/").lstrip("./")
        for protected in PROTECTED_GOVERNANCE_PREFIXES:
            if norm.startswith(protected):
                append_audit(
                    "SelfEvolutionEngine",
                    f"SECURITY_ALERT:GOVERNANCE_PROTECTED:{proposal.proposal_id}",
                    6,
                    norm,
                    db_path=self.db_path,
                )
                raise PermissionError(f"Governance/Security path '{norm}' cannot be self-modified.")

        code_hash = hashlib.sha256(proposal.candidate_code.encode("utf-8")).hexdigest()
        t0 = time.monotonic()
        sandbox_ok = False
        err_msg = ""

        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox_file = Path(tmpdir) / Path(norm).name
            sandbox_file.write_text(proposal.candidate_code, encoding="utf-8")
            try:
                py_compile.compile(str(sandbox_file), doraise=True)
                sandbox_ok = True
            except py_compile.PyCompileError as exc:
                err_msg = str(exc)

        bench_ms = round((time.monotonic() - t0) * 1000, 2)
        status = "SANDBOX_VERIFIED_AWAITING_FOUNDER" if sandbox_ok else "SANDBOX_FAILED"
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "INSERT INTO evolution_proposals "
                "(proposal_id, target_path, code_sha256, sandbox_passed, status, rationale, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(proposal_id) DO UPDATE SET "
                "code_sha256=excluded.code_sha256, sandbox_passed=excluded.sandbox_passed, status=excluded.status",
                (
                    proposal.proposal_id,
                    norm,
                    code_hash,
                    1 if sandbox_ok else 0,
                    status,
                    proposal.rationale,
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()
        finally:
            conn.close()

        append_audit(
            "SelfEvolutionEngine",
            f"EVOLUTION_{status}:{proposal.proposal_id}",
            4 if sandbox_ok else 3,
            f"sha256={code_hash[:12]} bench_ms={bench_ms}",
            db_path=self.db_path,
        )
        return {
            "proposal_id": proposal.proposal_id,
            "sandbox_passed": sandbox_ok,
            "status": status,
            "code_sha256": code_hash,
            "benchmark_ms": bench_ms,
            "error": err_msg,
        }

    def approve_deployment(
        self,
        proposal_id: str,
        control: SovereignFounderControl,
        nonce: str,
        signature: str,
    ) -> str:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT sandbox_passed, status FROM evolution_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        finally:
            conn.close()

        if not row:
            raise KeyError(f"Proposal not found: {proposal_id}")
        if not row[0]:
            raise PermissionError("Cannot approve proposal that failed sandbox verification.")

        audit_hash = control.authorize_action(
            actor="SelfEvolutionEngine",
            action_name=f"DEPLOY_EVOLUTION:{proposal_id}",
            risk_level=6,
            nonce=nonce,
            signature=signature,
            payload_summary=f"prev_status={row[1]}",
        )
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "UPDATE evolution_proposals SET status = 'FOUNDER_APPROVED' WHERE proposal_id = ?",
                (proposal_id,),
            )
            conn.commit()
        finally:
            conn.close()
        return audit_hash
