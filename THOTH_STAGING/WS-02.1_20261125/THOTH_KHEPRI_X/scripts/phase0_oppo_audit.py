import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path


def run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=5)
        return out.strip()
    except Exception:
        return None


def get_prop(name):
    return run_cmd(["getprop", name]) or "UNKNOWN"


def read_meminfo():
    info = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    key = parts[0].rstrip(":")
                    info[key] = int(parts[1])  # kB
    except Exception:
        pass
    total_kb = info.get("MemTotal", 0)
    avail_kb = info.get("MemAvailable", 0)
    swap_total_kb = info.get("SwapTotal", 0)
    swap_free_kb = info.get("SwapFree", 0)
    return {
        "ram_total_mb": round(total_kb / 1024.0, 2),
        "ram_available_mb": round(avail_kb / 1024.0, 2),
        "swap_total_mb": round(swap_total_kb / 1024.0, 2),
        "swap_free_mb": round(swap_free_kb / 1024.0, 2),
    }


def probe_thermals():
    zones = []
    base = Path("/sys/class/thermal")
    if not base.exists():
        return {"accessible": False, "zones": []}
    for z in sorted(base.glob("thermal_zone*")):
        try:
            z_type = (z / "type").read_text(encoding="utf-8").strip()
            raw_temp = (z / "temp").read_text(encoding="utf-8").strip()
            temp_c = round(int(raw_temp) / 1000.0, 2)
            zones.append({"zone": z.name, "type": z_type, "temp_c": temp_c})
        except Exception:
            continue
    return {"accessible": len(zones) > 0, "zones": zones[:15]}


def probe_gpu_npu_paths():
    candidates = [
        "/vendor/lib64/libvulkan.so",
        "/system/lib64/libvulkan.so",
        "/vendor/lib64/egl/libGLES_mali.so",
        "/vendor/lib64/libOpenCL.so",
        "/vendor/lib64/libneuron_runtime.so",
        "/vendor/lib64/libapu_mdw.so",
        "/dev/mali0",
        "/dev/kgsl-3d0",
    ]
    found = {}
    for p in candidates:
        try:
            found[p] = Path(p).exists()
        except Exception:
            found[p] = False
    return found


def probe_toolchains():
    tools = ["python3", "pip", "rustc", "cargo", "git", "adb", "rish", "llama-cli", "llama-server", "ollama"]
    result = {}
    for t in tools:
        path = shutil.which(t)
        if not path:
            result[t] = {"installed": False}
        else:
            ver = run_cmd([t, "--version"]) or "installed"
            result[t] = {"installed": True, "version": ver.splitlines()[0]}
    return result


def main():
    disk = shutil.disk_usage(".")
    profile = {
        "schema_version": "1.0",
        "profile_role": "ACTIVE_TARGET_OPPO",
        "audited_at": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "device": {
            "model": get_prop("ro.product.model"),
            "device": get_prop("ro.product.device"),
            "board_platform": get_prop("ro.board.platform"),
            "hardware": get_prop("ro.hardware"),
            "soc_model": get_prop("ro.soc.model"),
            "android_version": get_prop("ro.build.version.release"),
            "abi_list": get_prop("ro.product.cpu.abilist"),
        },
        "kernel_os": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_cores": os.cpu_count(),
        },
        "memory": read_meminfo(),
        "storage_gb": {
            "total": round(disk.total / (1024**3), 2),
            "free": round(disk.free / (1024**3), 2),
        },
        "thermals": probe_thermals(),
        "gpu_npu_visibility": probe_gpu_npu_paths(),
        "toolchains": probe_toolchains(),
    }

    out_path = Path("THOTH_KHEPRI_X/data/hardware_profile_oppo_cph2811.json")
    out_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("=== OPPO CPH2811 HARDWARE PROFILE SAVED ===")
    print(out_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
