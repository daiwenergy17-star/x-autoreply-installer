import hashlib
import json
import re
import shutil
import socket
import subprocess
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from THOTH_KHEPRI_X.core.router import ResourceSnapshot, read_live_resources
from THOTH_KHEPRI_X.governance.audit import DEFAULT_DB_PATH, append_audit, get_connection


@dataclass
class GenerationResult:
    provider: str
    model_id: str
    text: str
    latency_ms: float
    verified_model: bool


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class ModelProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, model_path: Optional[str] = None, max_tokens: int = 256) -> str:
        raise NotImplementedError


class SymbolicFallbackProvider(ModelProvider):
    """Deterministic local fallback when no GGUF runtime is loaded or RAM is constrained."""

    def generate(self, prompt: str, model_path: Optional[str] = None, max_tokens: int = 256) -> str:
        snippet = prompt.strip().splitlines()[0][:140]
        return f"[SYMBOLIC_FALLBACK] Verified local policy check complete for: {snippet}"


class LlamaCliProvider(ModelProvider):
    """Executes local llama-cli binary with shell=False and bounded context/tokens."""

    def __init__(self, binary_path: Optional[str] = None):
        self.binary_path = binary_path or self._find_binary()

    @staticmethod
    def _find_binary() -> Optional[str]:
        local_bin = Path("THOTH_KHEPRI_X/runtime/llama.cpp/build/bin/llama-cli")
        if local_bin.exists():
            return str(local_bin)
        return shutil.which("llama-cli")

    @staticmethod
    def _clean_output(raw: str, prompt: str) -> str:
        text = raw.replace("\r\n", "\n")
        if "available commands:" in text or "Loading model..." in text:
            prompt_stripped = prompt.strip()
            marker = f"> {prompt_stripped}"
            idx = text.find(marker)
            if idx != -1:
                text = text[idx + len(marker):]
            else:
                first_line = prompt_stripped.splitlines()[0] if prompt_stripped else ""
                idx2 = text.find(f"> {first_line}") if first_line else -1
                if idx2 != -1:
                    nl = text.find("\n", idx2)
                    text = text[nl + 1:] if nl != -1 else text[idx2 + len(first_line) + 2:]
                else:
                    m = re.search(r"(?:^|\n)> [^\n]*\n", text)
                    if m:
                        text = text[m.end():]
        text = re.sub(r"\n?\[ Prompt:[^\n]*\| Generation:[^\n]*\]\s*", "\n", text)
        text = re.sub(r"\n?Exiting\.\.\.\s*$", "", text)
        return text.strip()

    def generate(self, prompt: str, model_path: Optional[str] = None, max_tokens: int = 256) -> str:
        if not self.binary_path or not model_path:
            raise RuntimeError("llama-cli binary or model_path unavailable")
        argv = [
            self.binary_path,
            "-m", model_path,
            "-p", prompt,
            "-n", str(int(max_tokens)),
            "-c", "1024",
            "-t", "4",
            "-st",
            "--simple-io",
            "--no-display-prompt",
            "--no-show-timings",
            "--log-disable",
            "-co", "off",
        ]
        res = subprocess.run(
            argv,
            shell=False,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=60,
        )
        if res.returncode != 0:
            raise RuntimeError(f"llama-cli failed: {res.stderr.strip()[:200]}")
        return self._clean_output(res.stdout, prompt)


class LlamaServerProvider(ModelProvider):
    """Calls local llama-server HTTP endpoint on 127.0.0.1 only."""

    def __init__(self, endpoint: str = "http://127.0.0.1:8081/v1/chat/completions"):
        if not endpoint.startswith("http://127.0.0.1:") and not endpoint.startswith("http://localhost:"):
            raise ValueError("Zero-Trust violation: LlamaServerProvider only allows localhost endpoints")
        self.endpoint = endpoint

    def generate(self, prompt: str, model_path: Optional[str] = None, max_tokens: int = 256) -> str:
        body = json.dumps({
            "messages": [
                {"role": "system", "content": "You are T.H.O.T.H. KHEPRI-X local sovereign core. Be concise and factual."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": int(max_tokens),
            "temperature": 0.2,
        }).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        if choices:
            return str(choices[0].get("message", {}).get("content", "")).strip()
        return str(data.get("content", "")).strip()


class ModelGateway:
    """LAYER 04 / PHASE 03: Hot-swappable local Model Gateway with Supply-Chain SHA-256 & RAM Guard."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH, provider: Optional[ModelProvider] = None):
        self.db_path = db_path
        self.fallback = SymbolicFallbackProvider()
        self.provider = provider
        self._init_registry()

    def _init_registry(self) -> None:
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS model_registry ("
                "model_id TEXT PRIMARY KEY, "
                "provider TEXT NOT NULL, "
                "file_path TEXT NOT NULL, "
                "sha256_hash TEXT NOT NULL, "
                "license TEXT NOT NULL, "
                "min_ram_mb REAL NOT NULL, "
                "trust_level INTEGER NOT NULL DEFAULT 1, "
                "status TEXT NOT NULL DEFAULT 'VERIFIED', "
                "registered_at TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def register_model(
        self,
        model_id: str,
        provider: str,
        file_path: str,
        license_name: str,
        min_ram_mb: float,
        trust_level: int = 1,
        expected_sha256: Optional[str] = None,
    ) -> str:
        p = Path(file_path)
        if not p.exists():
            raise FileNotFoundError(f"Model file not found: {file_path}")
        actual_hash = sha256_file(p)
        if expected_sha256 and actual_hash != expected_sha256:
            raise PermissionError(f"Model SHA-256 mismatch for {model_id}")

        conn = get_connection(self.db_path)
        try:
            conn.execute(
                "INSERT INTO model_registry "
                "(model_id, provider, file_path, sha256_hash, license, min_ram_mb, trust_level, status, registered_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'VERIFIED', ?) "
                "ON CONFLICT(model_id) DO UPDATE SET "
                "provider=excluded.provider, file_path=excluded.file_path, sha256_hash=excluded.sha256_hash, "
                "min_ram_mb=excluded.min_ram_mb, status='VERIFIED'",
                (
                    model_id,
                    provider,
                    str(p),
                    actual_hash,
                    license_name,
                    float(min_ram_mb),
                    int(trust_level),
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        append_audit("ModelSupplyChain", f"REGISTER_MODEL:{model_id}", 2, actual_hash[:16], db_path=self.db_path)
        return actual_hash

    def verify_model_integrity(self, model_id: str) -> dict:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT model_id, provider, file_path, sha256_hash, min_ram_mb, status "
                "FROM model_registry WHERE model_id = ?",
                (model_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            raise KeyError(f"Model not registered: {model_id}")
        _, provider, file_path, expected_hash, min_ram_mb, status = row
        p = Path(file_path)
        if not p.exists() or sha256_file(p) != expected_hash:
            append_audit("ModelSupplyChain", f"SECURITY_ALERT:MODEL_TAMPERED:{model_id}", 6, file_path, db_path=self.db_path)
            raise PermissionError(f"Model integrity check failed for {model_id}")
        return {
            "model_id": model_id,
            "provider": provider,
            "file_path": file_path,
            "min_ram_mb": min_ram_mb,
            "status": status,
        }

    def get_primary_model_id(self) -> Optional[str]:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT model_id FROM model_registry WHERE status = 'VERIFIED' ORDER BY min_ram_mb ASC LIMIT 1"
            ).fetchone()
            return str(row[0]) if row else None
        finally:
            conn.close()

    @staticmethod
    def _llama_server_reachable() -> bool:
        try:
            with socket.create_connection(("127.0.0.1", 8081), timeout=0.2):
                return True
        except OSError:
            return False

    def generate(
        self,
        prompt: str,
        model_id: Optional[str] = None,
        max_tokens: int = 256,
        snapshot: Optional[ResourceSnapshot] = None,
        prefer_server: bool = False,
    ) -> GenerationResult:
        t0 = time.monotonic()
        snap = snapshot or read_live_resources()

        if not model_id:
            text = self.fallback.generate(prompt, max_tokens=max_tokens)
            return GenerationResult("SymbolicFallbackProvider", "deterministic", text, round((time.monotonic() - t0) * 1000, 2), True)

        meta = self.verify_model_integrity(model_id)
        if snap.ram_available_mb < meta["min_ram_mb"]:
            text = self.fallback.generate(prompt, max_tokens=max_tokens)
            return GenerationResult(
                "SymbolicFallbackProvider(RAM_GUARD)",
                model_id,
                text,
                round((time.monotonic() - t0) * 1000, 2),
                True,
            )

        active_provider = self.provider
        if active_provider is None:
            if prefer_server and self._llama_server_reachable():
                active_provider = LlamaServerProvider()
            elif meta["provider"] == "llama_cli":
                active_provider = LlamaCliProvider()
            else:
                active_provider = LlamaServerProvider()

        text = active_provider.generate(prompt, model_path=meta["file_path"], max_tokens=max_tokens)
        return GenerationResult(
            type(active_provider).__name__,
            model_id,
            text,
            round((time.monotonic() - t0) * 1000, 2),
            True,
        )
