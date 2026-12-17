from dataclasses import dataclass
from typing import Optional

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit
from THOTH_KHEPRI_X.qx.research import QXDiscoveryEngine
from THOTH_KHEPRI_X.world.digital_twin import PredictiveDigitalTwin, SimulationScenario

ETIR_CLASSIFICATIONS = {
    "CONFIRMED_NATURAL_PHENOMENON",
    "UNCONFIRMED_OBSERVATION",
    "STATISTICAL_ANOMALY",
    "CANDIDATE_TECHNOSIGNATURE",
    "INDEPENDENTLY_VERIFIED_EVIDENCE",
    "UNKNOWN_INSUFFICIENT_DATA",
}

HIGH_RISK_DOMAINS = {"TSI-NANO", "SDEI"}


@dataclass
class DiscoverySubmission:
    domain: str
    observation: str
    provenance: str
    quality_score: float
    hypothesis_statement: str
    multi_instrument_verified: bool = False
    natural_explanation_ruled_out: bool = False


class ScientificEcosystemHub:
    """SECTION 04 & 05: Reuses QX Core, Digital Twin, and Founder Control across 5 Domains."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self.qx = QXDiscoveryEngine(db_path=self.db_path)
        self.twin = PredictiveDigitalTwin(db_path=self.db_path)

    def submit_discovery(self, sub: DiscoverySubmission) -> dict:
        ev_id = self.qx.record_evidence(sub.domain, sub.observation, sub.provenance, sub.quality_score)
        hyp_id = self.qx.propose_hypothesis(sub.domain, sub.hypothesis_statement, [ev_id], uncertainty=0.5)

        epistemic_label = "HYPOTHESIS / SPECULATIVE MODEL"
        etir_class: Optional[str] = None

        if sub.domain == "ETIR":
            # Never conclude extraterrestrial origin simply because signal is unexplained
            if sub.multi_instrument_verified and sub.natural_explanation_ruled_out:
                etir_class = "CANDIDATE_TECHNOSIGNATURE"
            elif sub.quality_score < 0.5:
                etir_class = "UNKNOWN_INSUFFICIENT_DATA"
            else:
                etir_class = "UNCONFIRMED_OBSERVATION"

        safety_review_required = sub.domain in HIGH_RISK_DOMAINS
        return {
            "domain": sub.domain,
            "evidence_id": ev_id,
            "hypothesis_id": hyp_id,
            "epistemic_label": epistemic_label,
            "etir_classification": etir_class,
            "safety_review_required": safety_review_required,
        }

    def run_sdei_deployment_gate(
        self,
        hypothesis_id: int,
        control: SovereignFounderControl,
        nonce: str = "",
        signature: str = "",
    ) -> dict:
        hyp = self.qx.get_hypothesis(hypothesis_id)
        sim = self.twin.simulate(
            SimulationScenario(f"SDEI_PROTO_{hypothesis_id}", model_ram_mb=512.0, concurrent_agents=2)
        )
        # High-risk scientific deployment always requires explicit LVL 6 Founder Approval
        audit_hash = control.authorize_action(
            actor="SDEI-Pipeline",
            action_name=f"SDEI_CONTROLLED_IMPL:{hypothesis_id}",
            risk_level=6,
            nonce=nonce,
            signature=signature,
            payload_summary=f"domain={hyp['domain']} sim={sim.swap_risk}",
        )
        append_audit("SDEI-Pipeline", f"SDEI_DEPLOYED:#{hypothesis_id}", 6, audit_hash[:16], db_path=self.db_path)
        return {"deployed": True, "hypothesis_id": hypothesis_id, "simulation": sim.summary, "audit_hash": audit_hash}
