import json
import subprocess
import os
import shutil
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class ResourceSnapshot:
    ram_total_mb: float
    ram_available_mb: float
    load_avg_1m: float
    llama_cli_available: bool
    llama_server_available: bool
    ollama_available: bool
    battery_percentage: Optional[float] = None
    battery_temperature_c: Optional[float] = None
    battery_status: Optional[str] = None


@dataclass
class RouteDecision:
    selected_backend: str
    model_tier: str
    compute_priority: int
    reason: str
    cloud_allowed: bool = False


def read_battery_status() -> dict:
    """Read Android battery status via Termux:API. Returns empty dict if unavailable."""
    try:
        result = subprocess.run(
            ["termux-battery-status"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
    except Exception:
        pass
    return {}


def read_live_resources() -> ResourceSnapshot:
    mem_total_kb = 0
    mem_avail_kb = 0
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    mem_avail_kb = int(line.split()[1])
    except OSError:
        pass

    load1 = 0.0
    try:
        if hasattr(os, "getloadavg"):
            load1, _, _ = os.getloadavg()
        else:
            with open("/proc/loadavg", "r", encoding="utf-8") as lf:
                load1 = float(lf.read().split()[0])
    except (AttributeError, OSError, ValueError, IndexError):
        load1 = 0.0

    battery = read_battery_status()
    return ResourceSnapshot(
        ram_total_mb=round(mem_total_kb / 1024.0, 2),
        ram_available_mb=round(mem_avail_kb / 1024.0, 2),
        load_avg_1m=round(float(load1), 2),
        llama_cli_available=(shutil.which("llama-cli") is not None or Path("THOTH_KHEPRI_X/runtime/llama.cpp/build/bin/llama-cli").exists()),
        llama_server_available=(shutil.which("llama-server") is not None or Path("THOTH_KHEPRI_X/runtime/llama.cpp/build/bin/llama-server").exists()),
        ollama_available=shutil.which("ollama") is not None,
        battery_percentage=battery.get("percentage"),
        battery_temperature_c=battery.get("temperature"),
        battery_status=battery.get("status"),
    )


class SiliconAwareModelRouter:
    """Section 10: Local-First, RAM & Thermal-Empathy Model & Compute Router."""

    MIN_RAM_FOR_3B_SLM_MB = 2600.0
    MIN_RAM_FOR_1B_SLM_MB = 1400.0

    def route(
        self,
        task_category: str,
        complexity: str,
        sensitivity_level: int,
        founder_cloud_approved: bool = False,
        snapshot: Optional[ResourceSnapshot] = None,
    ) -> RouteDecision:
        snap = snapshot or read_live_resources()
        has_local_llm = snap.llama_server_available or snap.llama_cli_available or snap.ollama_available

        # Sensitive data (Level >= 5) must never leave local device automatically
        if sensitivity_level >= 5:
            if has_local_llm and snap.ram_available_mb >= self.MIN_RAM_FOR_1B_SLM_MB:
                return RouteDecision(
                    selected_backend="LOCAL_CPU_LLAMA",
                    model_tier="SLM-1B-3B-Q4",
                    compute_priority=1,
                    reason=f"High sensitivity (LVL{sensitivity_level}); forced local-only execution.",
                )
            return RouteDecision(
                selected_backend="LOCAL_NEURO_SYMBOLIC_RULES",
                model_tier="DETERMINISTIC_ENGINE",
                compute_priority=1,
                reason=f"High sensitivity (LVL{sensitivity_level}); deterministic symbolic verifier active.",
            )

        # Standard Local-First priority
        if has_local_llm:
            if complexity == "HIGH" and snap.ram_available_mb >= self.MIN_RAM_FOR_3B_SLM_MB:
                return RouteDecision(
                    selected_backend="LOCAL_CPU_LLAMA",
                    model_tier="SLM-3B-Q4",
                    compute_priority=1,
                    reason=f"Sufficient RAM ({snap.ram_available_mb} MB) for 3B local model.",
                )
            if snap.ram_available_mb >= self.MIN_RAM_FOR_1B_SLM_MB:
                return RouteDecision(
                    selected_backend="LOCAL_CPU_LLAMA",
                    model_tier="SLM-1B-Q4",
                    compute_priority=1,
                    reason=f"Conserving RAM ({snap.ram_available_mb} MB); using lightweight 1B local model.",
                )

        # Fallback to deterministic local symbolic planner (0 extra RAM)
        if not founder_cloud_approved:
            return RouteDecision(
                selected_backend="LOCAL_NEURO_SYMBOLIC_RULES",
                model_tier="DETERMINISTIC_ENGINE",
                compute_priority=1,
                reason="No local LLM binary installed or RAM constrained; local symbolic engine selected (Cloud blocked).",
            )

        return RouteDecision(
            selected_backend="OPTIONAL_CLOUD_CONNECTOR",
            model_tier="FOUNDER_APPROVED_CLOUD",
            compute_priority=4,
            reason=f"Founder explicitly approved optional cloud for category={task_category}.",
            cloud_allowed=True,
        )
