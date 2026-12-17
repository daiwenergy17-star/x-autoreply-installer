import re
from dataclasses import dataclass, field
from typing import List


@dataclass
class ReasoningPlan:
    task_category: str
    complexity: str
    estimated_risk_level: int
    epistemic_status: str  # FACT | HYPOTHESIS | PREDICTION | UNKNOWN
    requires_founder_approval: bool
    dag_steps: List[str] = field(default_factory=list)
    confidence: float = 0.0
    rationale: str = ""


class NeuroSymbolicPlanner:
    """LAYER 02 / MODULE 02: Epistemic Classification, Risk Assessment & DAG Planner."""

    CRITICAL_PATTERNS = re.compile(
        r"\b(deploy|self-modify|delete|wipe|rm\s+-rf|chmod|chown|kill\s+switch|escalation|sudo|su\b|flash|root)\b",
        re.IGNORECASE,
    )
    OS_PATTERNS = re.compile(
        r"\b(battery_check|battery|memory_info|memory|ram|disk_info|disk|uptime|kernel_info|kernel|device_model|device|process|adb|shizuku|shell|os)\b",
        re.IGNORECASE,
    )
    RESEARCH_PATTERNS = re.compile(
        r"\b(research|hypothesis|experiment|nano|cosmic|seti|astro|physics|verify|proof|theorem)\b",
        re.IGNORECASE,
    )
    CODE_PATTERNS = re.compile(
        r"\b(code|refactor|build|compile|rust|python|test|patch|debug|architecture|audit)\b",
        re.IGNORECASE,
    )

    def classify_epistemic_status(self, goal_text: str) -> str:
        lower = goal_text.lower()
        if any(w in lower for w in ("predict", "forecast", "simulate", "what-if")):
            return "PREDICTION"
        if any(w in lower for w in ("hypothesis", "theory", "speculate", "propose", "discover")):
            return "HYPOTHESIS"
        if any(w in lower for w in ("audit", "check", "measure", "verify", "status", "inspect")):
            return "FACT"
        return "UNKNOWN"

    def plan(self, goal_text: str) -> ReasoningPlan:
        cleaned = goal_text.strip()
        if not cleaned:
            return ReasoningPlan(
                task_category="INVALID",
                complexity="LOW",
                estimated_risk_level=1,
                epistemic_status="UNKNOWN",
                requires_founder_approval=False,
                dag_steps=["Reject empty input"],
                confidence=1.0,
                rationale="Empty goal cannot be planned.",
            )

        epistemic = self.classify_epistemic_status(cleaned)

        if self.CRITICAL_PATTERNS.search(cleaned):
            risk_level = 6
            complexity = "HIGH"
            category = "SYSTEM_CRITICAL"
            steps = [
                "1. Isolate request & evaluate security boundary",
                "2. Run Adversarial Red-Team & Formal constraint check",
                "3. Pause execution & create Founder Approval Request (LVL6)",
                "4. Execute atomic action only after HMAC verification",
            ]
            conf = 0.96
            rationale = "Matched system-critical keywords; explicit Founder Approval Gate mandatory."
        elif self.OS_PATTERNS.search(cleaned):
            risk_level = 2
            complexity = "MEDIUM"
            category = "OS_TELEMETRY_OR_ACTION"
            steps = [
                "1. Map request to Zero-Trust OS Allowlist",
                "2. Verify Kill Switch is ARMED",
                "3. Execute non-shell guarded command",
                "4. Record output to os_action_logs & Merkle audit chain",
            ]
            conf = 0.94
            rationale = "Matched OS telemetry/action scope; routed via Zero-Trust OS Guard."
        elif self.RESEARCH_PATTERNS.search(cleaned):
            risk_level = 2
            complexity = "HIGH"
            category = "SCIENTIFIC_DISCOVERY"
            steps = [
                "1. Classify claims (Fact / Hypothesis / Prediction / Unknown)",
                "2. Retrieve verified evidence & provenance",
                "3. Run Adversarial Falsification review",
                "4. Emit reproducible report (never auto-promote hypothesis to fact)",
            ]
            conf = 0.91
            rationale = "Matched scientific research domain; epistemic guardrails enforced."
        elif self.CODE_PATTERNS.search(cleaned):
            risk_level = 3
            complexity = "HIGH"
            category = "SOFTWARE_ENGINEERING"
            steps = [
                "1. Analyze architecture & existing module contracts",
                "2. Generate minimal surgical implementation",
                "3. Run unit & integration verification harness",
                "4. Require Founder approval before production deployment",
            ]
            conf = 0.93
            rationale = "Matched software engineering workflow (Module 07)."
        else:
            risk_level = 2
            complexity = "LOW"
            category = "GENERAL_ANALYSIS"
            steps = [
                "1. Parse intent & check memory fabric",
                "2. Synthesize structured response",
                "3. Log audit trail",
            ]
            conf = 0.85
            rationale = "General analytical task routed through standard pipeline."

        return ReasoningPlan(
            task_category=category,
            complexity=complexity,
            estimated_risk_level=risk_level,
            epistemic_status=epistemic,
            requires_founder_approval=(risk_level >= 5),
            dag_steps=steps,
            confidence=conf,
            rationale=rationale,
        )
