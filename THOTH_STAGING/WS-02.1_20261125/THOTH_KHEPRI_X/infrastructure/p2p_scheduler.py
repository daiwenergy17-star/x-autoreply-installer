from dataclasses import dataclass
from typing import List, Optional


@dataclass
class ComputeNode:
    node_id: str
    is_local: bool
    verified_identity: bool
    trust_level: int          # 1..10
    perf_score: float         # relative score
    available_ram_mb: float
    thermal_c: float          # <= 0 if unknown
    on_ac_power: bool
    cost_per_unit: float


@dataclass
class ScheduleRequest:
    task_id: str
    required_ram_mb: float
    min_trust_level: int
    data_sensitivity: int     # 1..6 (Section 02 permission levels)
    max_thermal_c: float = 44.0


class TrustAwareComputeScheduler:
    """EXTENSION 01 & 06 / PHASE 12: 7-Factor Local-First & Trust-Aware Scheduler."""

    def select_node(self, req: ScheduleRequest, nodes: List[ComputeNode]) -> Optional[ComputeNode]:
        eligible: List[tuple[float, ComputeNode]] = []
        for n in nodes:
            if not n.verified_identity:
                continue
            # Sensitive tasks (>= LVL 5) must stay strictly local
            if req.data_sensitivity >= 5 and not n.is_local:
                continue
            if n.trust_level < req.min_trust_level:
                continue
            if n.available_ram_mb < req.required_ram_mb:
                continue
            if n.thermal_c > 0 and n.thermal_c > req.max_thermal_c:
                continue

            score = 0.0
            if n.is_local:
                score += 50.0  # Law 03: Bare-Metal Local-First
            score += n.trust_level * 4.0
            score += min(n.perf_score, 100.0) * 0.3
            if n.on_ac_power:
                score += 8.0
            score -= n.cost_per_unit * 10.0
            eligible.append((score, n))

        if not eligible:
            return None
        eligible.sort(key=lambda item: item[0], reverse=True)
        return eligible[0][1]
