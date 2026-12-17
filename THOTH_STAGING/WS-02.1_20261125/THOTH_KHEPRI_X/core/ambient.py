import time
from dataclasses import dataclass
from typing import Dict, List

from THOTH_KHEPRI_X.core.router import ResourceSnapshot


@dataclass
class AmbientNotice:
    code: str
    severity: str  # INFO | WARN | CRITICAL
    message: str


class AmbientProactiveEngine:
    """MODULE 10 / LAW 09: Non-Intrusive Context Monitoring with Alert Cooldown."""

    def __init__(self, cooldown_seconds: float = 120.0):
        self.cooldown_seconds = cooldown_seconds
        self._last_emitted: Dict[str, float] = {}

    def evaluate(
        self,
        snapshot: ResourceSnapshot,
        merkle_valid: bool,
        pending_approvals: int,
        now: float | None = None,
    ) -> List[AmbientNotice]:
        ts = now if now is not None else time.monotonic()
        candidates: List[AmbientNotice] = []

        if not merkle_valid:
            candidates.append(
                AmbientNotice("MERKLE_INTEGRITY_ALERT", "CRITICAL", "Audit chain tampering detected!")
            )
        if snapshot.ram_available_mb > 0 and snapshot.ram_available_mb < 1600.0:
            candidates.append(
                AmbientNotice(
                    "LOW_RAM_ADVISORY",
                    "WARN",
                    f"Available RAM low ({snapshot.ram_available_mb} MB); keeping symbolic fallback active.",
                )
            )
        if pending_approvals > 0:
            candidates.append(
                AmbientNotice(
                    "PENDING_FOUNDER_APPROVAL",
                    "INFO",
                    f"{pending_approvals} critical action(s) awaiting Founder signature.",
                )
            )

        # Battery / thermal telemetry from Termux:API
        if snapshot.battery_percentage is not None:
            pct = snapshot.battery_percentage
            if pct <= 5.0:
                candidates.append(
                    AmbientNotice("BATTERY_CRITICAL", "CRITICAL", f"Battery at {pct}% — connect charger immediately.")
                )
            elif pct <= 15.0:
                candidates.append(
                    AmbientNotice("LOW_BATTERY", "WARN", f"Battery low ({pct}%); consider pausing heavy workloads.")
                )

        if snapshot.battery_temperature_c is not None:
            temp = snapshot.battery_temperature_c
            if temp >= 45.0:
                candidates.append(
                    AmbientNotice("HIGH_BATTERY_TEMP", "CRITICAL", f"Battery temperature {temp}°C — thermal throttling likely.")
                )
            elif temp >= 42.0:
                candidates.append(
                    AmbientNotice("HIGH_BATTERY_TEMP", "WARN", f"Battery temperature {temp}°C — monitor thermals.")
                )

        emitted: List[AmbientNotice] = []
        for notice in candidates:
            last = self._last_emitted.get(notice.code)
            if last is None or (ts - last) >= self.cooldown_seconds:
                self._last_emitted[notice.code] = ts
                emitted.append(notice)
        return emitted
