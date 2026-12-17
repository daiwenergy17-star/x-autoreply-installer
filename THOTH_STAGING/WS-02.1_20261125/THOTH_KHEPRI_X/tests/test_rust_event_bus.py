import os
import subprocess
import threading
import unittest
from pathlib import Path

from THOTH_KHEPRI_X.infrastructure.bus_client import EventBusClient

BIN_PATH = Path("THOTH_KHEPRI_X/infrastructure/event_bus/target/release/thoth_event_bus")


class TestRustEventBus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = os.environ.copy()
        env["THOTH_BUS_ADDR"] = "127.0.0.1:0"
        cls.proc = subprocess.Popen(
            [str(BIN_PATH)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        ready_line = cls.proc.stdout.readline().strip()
        assert ready_line.startswith("THOTH_RUST_BUS_READY "), f"Bus failed to start: {ready_line}"
        addr = ready_line.split()[1]
        host, port_str = addr.split(":")
        cls.client = EventBusClient(host=host, port=int(port_str))

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=3)

    def test_ping_publish_subscribe_and_history(self):
        pong = self.client.ping()
        self.assertEqual(pong["total_events"], 0)

        received = []
        ready_evt = threading.Event()

        def sub_worker():
            gen = self.client.subscribe()
            ready_evt.set()
            for ev in gen:
                received.append(ev)
                if len(received) >= 2:
                    break

        t = threading.Thread(target=sub_worker, daemon=True)
        t.start()
        ready_evt.wait(timeout=2)

        seq1 = self.client.publish("TASK_CREATED", "t-101", "Founder", {"goal": "Audit OPPO CPH2811"})
        seq2 = self.client.publish("ACTION_AUTHORIZED", "t-101", "FounderControl", {"risk_level": 2})
        self.assertEqual(seq1, 1)
        self.assertEqual(seq2, 2)

        t.join(timeout=3)
        self.assertEqual(len(received), 2)
        self.assertEqual(received[0]["event_type"], "TASK_CREATED")
        self.assertEqual(received[1]["payload"]["risk_level"], 2)

        hist = self.client.history(10)
        self.assertEqual(len(hist), 2)

    def test_rust_rejects_invalid_event_type(self):
        resp = self.client.publish_raw("PUB UNKNOWN_EVENT t-999 RogueAgent {}")
        self.assertEqual(resp, "ERR INVALID_EVENT_TYPE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
