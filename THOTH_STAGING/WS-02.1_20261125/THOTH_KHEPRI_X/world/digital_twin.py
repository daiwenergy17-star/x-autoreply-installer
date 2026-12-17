import time
from dataclasses import dataclass
from typing import List

from THOTH_KHEPRI_X.core.router import ResourceSnapshot, read_live_resources
from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit, get_connection


@dataclass
class SimulationScenario:
    scenario_name: str
    model_ram_mb: float
    concurrent_agents: int
    agent_ram_mb_each: float = 45.0
    reserve_os_headroom_mb: float = 1200.0


@dataclass
class SimulationOutcome:
    scenario_name: str
    epistemic_label: str
    projected_free_ram_mb: float
    swap_risk: str  # LOW | MEDIUM | CRITICAL
    recommended: bool
    summary: str
    disclaimer: str = "Simulation is not proof of physical experimental results."


class PredictiveDigitalTwin:
    """MODULE 09 / PHASE 11: Counterfactual & What-If Simulator for OPPO CPH2811."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_tables()

    def _init_tables(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS digital_twin_runs ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "scenario_name TEXT NOT NULL, "
                "projected_free_ram_mb REAL NOT NULL, "
                "swap_risk TEXT NOT NULL, "
                "recommended INTEGER NOT NULL, "
                "summary TEXT NOT NULL, "
                "timestamp TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def simulate(self, scenario: SimulationScenario, snapshot: ResourceSnapshot | None = None) -> SimulationOutcome:
        snap = snapshot or read_live_resources()
        total_demand = scenario.model_ram_mb + (scenario.concurrent_agents * scenario.agent_ram_mb_each)
        projected_free = round(snap.ram_available_mb - total_demand, 2)

        if projected_free >= scenario.reserve_os_headroom_mb:
            swap_risk = "LOW"
            recommended = True
        elif projected_free >= 400.0:
            swap_risk = "MEDIUM"
            recommended = True
        else:
            swap_risk = "CRITICAL"
            recommended = False

        summary = (
            f"Avail={snap.ram_available_mb}MB, Demand={round(total_demand, 2)}MB -> "
            f"ProjectedFree={projected_free}MB (Risk={swap_risk})"
        )

        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "INSERT INTO digital_twin_runs "
                "(scenario_name, projected_free_ram_mb, swap_risk, recommended, summary, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (scenario.scenario_name, projected_free, swap_risk, 1 if recommended else 0, summary, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()
        finally:
            conn.close()

        append_audit("DigitalTwin", f"SIMULATE:{scenario.scenario_name}", 2, summary, db_path=self.db_path)

        return SimulationOutcome(
            scenario_name=scenario.scenario_name,
            epistemic_label="PREDICTION",
            projected_free_ram_mb=projected_free,
            swap_risk=swap_risk,
            recommended=recommended,
            summary=summary,
        )

    def counterfactual_compare(self, scenarios: List[SimulationScenario], snapshot: ResourceSnapshot | None = None) -> List[SimulationOutcome]:
        snap = snapshot or read_live_resources()
        return [self.simulate(s, snapshot=snap) for s in scenarios]
