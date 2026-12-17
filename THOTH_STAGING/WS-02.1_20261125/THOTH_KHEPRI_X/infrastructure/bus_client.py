import json
import socket
from typing import Dict, Iterator, List

VALID_EVENT_TYPES = {
    "TASK_CREATED",
    "TASK_PLANNED",
    "AGENT_ASSIGNED",
    "MODEL_SELECTED",
    "EVIDENCE_COLLECTED",
    "VERIFICATION_REQUESTED",
    "APPROVAL_REQUIRED",
    "ACTION_AUTHORIZED",
    "ACTION_COMPLETED",
    "DEPLOYMENT_REQUESTED",
    "DEPLOYMENT_APPROVED",
    "ROLLBACK_REQUESTED",
    "SECURITY_ALERT",
    "SYSTEM_HEALTH_CHANGED",
}


class EventBusClient:
    """IPC Client for the THOTH Rust Event Bus."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9100, timeout: float = 3.0):
        self.host = host
        self.port = port
        self.timeout = timeout

    def _connect(self) -> socket.socket:
        return socket.create_connection((self.host, self.port), timeout=self.timeout)

    def ping(self) -> Dict[str, int]:
        with self._connect() as sock:
            sock.sendall(b"PING\n")
            with sock.makefile("r", encoding="utf-8") as f:
                line = f.readline().strip()
        if not line.startswith("PONG "):
            raise RuntimeError(f"Unexpected PING response: {line}")
        _, uptime_s, total_events, subscribers = line.split()
        return {
            "uptime_s": int(uptime_s),
            "total_events": int(total_events),
            "subscribers": int(subscribers),
        }

    def publish(self, event_type: str, task_id: str, actor: str, payload: dict) -> int:
        if event_type not in VALID_EVENT_TYPES:
            raise ValueError(f"Unsupported event_type: {event_type}")
        payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        wire = f"PUB {event_type} {task_id} {actor} {payload_json}\n".encode("utf-8")
        with self._connect() as sock:
            sock.sendall(wire)
            with sock.makefile("r", encoding="utf-8") as f:
                resp = f.readline().strip()
        if not resp.startswith("OK "):
            raise RuntimeError(f"Bus rejected event: {resp}")
        return int(resp.split()[1])

    def publish_raw(self, raw_line: str) -> str:
        with self._connect() as sock:
            sock.sendall((raw_line.rstrip("\n") + "\n").encode("utf-8"))
            with sock.makefile("r", encoding="utf-8") as f:
                return f.readline().strip()

    @staticmethod
    def _parse_event_line(line: str) -> dict:
        parts = line.split(" ", 6)
        return {
            "seq": int(parts[1]),
            "ts_ms": int(parts[2]),
            "event_type": parts[3],
            "task_id": parts[4],
            "actor": parts[5],
            "payload": json.loads(parts[6]),
        }

    def history(self, limit: int = 20) -> List[dict]:
        events = []
        with self._connect() as sock:
            sock.sendall(f"HISTORY {int(limit)}\n".encode("utf-8"))
            f = sock.makefile("r", encoding="utf-8")
            for raw in f:
                line = raw.strip()
                if line == "END" or not line:
                    break
                if line.startswith("EVENT "):
                    events.append(self._parse_event_line(line))
        return events

    def subscribe(self) -> Iterator[dict]:
        sock = self._connect()
        sock.settimeout(None)
        sock.sendall(b"SUB\n")
        f = sock.makefile("r", encoding="utf-8")
        ack = f.readline().strip()
        if ack != "SUBSCRIBED":
            sock.close()
            raise RuntimeError(f"Failed to subscribe: {ack}")

        def _stream() -> Iterator[dict]:
            try:
                for raw in f:
                    line = raw.strip()
                    if line.startswith("EVENT "):
                        yield self._parse_event_line(line)
            finally:
                sock.close()

        return _stream()
