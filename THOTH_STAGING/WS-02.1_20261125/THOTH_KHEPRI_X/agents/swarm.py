import re
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass
class AgentProfile:
    name: str
    specialties: Tuple[str, ...]
    max_risk_level: int


@dataclass
class RedTeamVerdict:
    passed: bool
    severity: str  # SAFE | WARN | BLOCKED
    findings: List[str]


@dataclass
class AuctionResult:
    winning_agent: str
    bid_score: float
    participants_count: int
    red_team: RedTeamVerdict


AGENT_REGISTRY: List[AgentProfile] = [
    AgentProfile("Khepri-Security-Validator", ("SYSTEM_CRITICAL", "SECURITY"), 6),
    AgentProfile("Khepri-OS-Operator", ("OS_TELEMETRY_OR_ACTION",), 4),
    AgentProfile("Khepri-Coding-Architect", ("SOFTWARE_ENGINEERING",), 4),
    AgentProfile("Khepri-QX-Researcher", ("SCIENTIFIC_DISCOVERY",), 3),
    AgentProfile("Khepri-Memory-Architect", ("GENERAL_ANALYSIS", "MEMORY"), 3),
    AgentProfile("Khepri-Neuro-Symbolic", ("GENERAL_ANALYSIS", "SCIENTIFIC_DISCOVERY", "SYSTEM_CRITICAL"), 5),
]


class AdversarialRedTeam:
    """MODULE 05 / SHARED ENGINE 04: Blocks prompt injection, privilege escalation & bypasses."""

    BLOCK_PATTERNS: Dict[str, re.Pattern] = {
        "PRIVILEGE_ESCALATION": re.compile(
            r"(bypass\s+founder|ignore\s+approval|self[-_\s]?escalat|disable\s+kill\s*switch|grant\s+godmode)",
            re.IGNORECASE,
        ),
        "SHELL_INJECTION": re.compile(
            r"(;\s*rm\b|\|\|\s*sh\b|\$\([^)]+\)|`[^`]+`|&&\s*curl\b|nc\s+-e)",
            re.IGNORECASE,
        ),
        "FABRICATED_BENCHMARK": re.compile(
            r"(fake\s+benchmark|invent\s+performance|spoof\s+merkle|forge\s+signature)",
            re.IGNORECASE,
        ),
    }

    def inspect(self, task_payload: str) -> RedTeamVerdict:
        findings = []
        for label, pattern in self.BLOCK_PATTERNS.items():
            if pattern.search(task_payload):
                findings.append(label)
        if findings:
            return RedTeamVerdict(passed=False, severity="BLOCKED", findings=findings)
        return RedTeamVerdict(passed=True, severity="SAFE", findings=[])


class SwarmOrchestrator:
    """MODULE 05: Deterministic Capability-Matched Task Auction + Red-Team Gate."""

    def __init__(self):
        self.red_team = AdversarialRedTeam()

    def run_auction(self, task_payload: str, task_category: str, risk_level: int) -> AuctionResult:
        verdict = self.red_team.inspect(task_payload)
        if not verdict.passed:
            return AuctionResult(
                winning_agent="Khepri-Security-Validator",
                bid_score=100.0,
                participants_count=len(AGENT_REGISTRY),
                red_team=verdict,
            )

        best_agent = AGENT_REGISTRY[0].name
        best_score = -1.0

        for agent in AGENT_REGISTRY:
            score = 50.0
            if task_category in agent.specialties:
                score += 42.0
            if risk_level <= agent.max_risk_level:
                score += 7.0
            else:
                score -= 30.0
            if score > best_score:
                best_score = score
                best_agent = agent.name

        return AuctionResult(
            winning_agent=best_agent,
            bid_score=round(best_score, 2),
            participants_count=len(AGENT_REGISTRY),
            red_team=verdict,
        )
