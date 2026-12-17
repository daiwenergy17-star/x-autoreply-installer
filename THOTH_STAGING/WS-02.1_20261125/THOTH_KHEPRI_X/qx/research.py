import time
from typing import List

from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit, get_connection

SUPPORTED_DOMAINS = {"TSI", "TSI-NANO", "SDEI", "CASI", "ETIR"}


class QXDiscoveryEngine:
    """MODULE 03 / SECTION 06: Scientific Evidence Provenance & Epistemic Lifecycle."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_tables()

    def _init_tables(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS qx_evidence ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "domain TEXT NOT NULL, "
                "observation TEXT NOT NULL, "
                "provenance TEXT NOT NULL, "
                "quality_score REAL NOT NULL, "
                "timestamp TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS qx_hypotheses ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "domain TEXT NOT NULL, "
                "statement TEXT NOT NULL, "
                "epistemic_stage TEXT NOT NULL DEFAULT 'HYPOTHESIS', "
                "evidence_ids TEXT NOT NULL, "
                "falsification_notes TEXT DEFAULT '', "
                "uncertainty REAL NOT NULL DEFAULT 0.5, "
                "timestamp TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def record_evidence(self, domain: str, observation: str, provenance: str, quality_score: float) -> int:
        if domain not in SUPPORTED_DOMAINS:
            raise ValueError(f"Unsupported domain: {domain}")
        if not (0.0 <= quality_score <= 1.0):
            raise ValueError("quality_score must be between 0.0 and 1.0")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        conn = get_connection(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO qx_evidence (domain, observation, provenance, quality_score, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (domain, observation, provenance, float(quality_score), ts),
            )
            ev_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()
        append_audit("Khepri-QX-Researcher", f"QX_EVIDENCE:{domain}", 2, provenance, db_path=self.db_path)
        return ev_id

    def propose_hypothesis(
        self, domain: str, statement: str, evidence_ids: List[int], uncertainty: float = 0.5
    ) -> int:
        if domain not in SUPPORTED_DOMAINS:
            raise ValueError(f"Unsupported domain: {domain}")
        if not evidence_ids:
            raise ValueError("Hypothesis must link to at least one evidence ID")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        ev_str = ",".join(str(int(i)) for i in evidence_ids)
        conn = get_connection(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO qx_hypotheses "
                "(domain, statement, epistemic_stage, evidence_ids, uncertainty, timestamp) "
                "VALUES (?, ?, 'HYPOTHESIS', ?, ?, ?)",
                (domain, statement, ev_str, float(uncertainty), ts),
            )
            hyp_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()
        append_audit("Khepri-QX-Researcher", f"QX_HYPOTHESIS:{domain}#{hyp_id}", 2, statement[:100], db_path=self.db_path)
        return hyp_id

    def run_falsification(self, hypothesis_id: int, contradicted: bool, notes: str) -> str:
        """Shared Engine 04: Never promotes to VERIFIED_RESULT automatically; can falsify."""
        new_stage = "FALSIFIED" if contradicted else "TESTED_MODEL"
        conn = get_connection(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE qx_hypotheses SET epistemic_stage = ?, falsification_notes = ? WHERE id = ?",
                (new_stage, notes, int(hypothesis_id)),
            )
            if cur.rowcount == 0:
                raise KeyError(f"Hypothesis id={hypothesis_id} not found")
            conn.commit()
        finally:
            conn.close()
        append_audit("Adversarial-Scientific-Review", f"QX_{new_stage}:#{hypothesis_id}", 2, notes[:100], db_path=self.db_path)
        return new_stage

    def get_hypothesis(self, hypothesis_id: int) -> dict:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT id, domain, statement, epistemic_stage, evidence_ids, falsification_notes, uncertainty, timestamp "
                "FROM qx_hypotheses WHERE id = ?",
                (int(hypothesis_id),),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            raise KeyError(f"Hypothesis id={hypothesis_id} not found")
        return {
            "id": row[0],
            "domain": row[1],
            "statement": row[2],
            "epistemic_stage": row[3],
            "evidence_ids": row[4],
            "falsification_notes": row[5],
            "uncertainty": row[6],
            "timestamp": row[7],
        }
