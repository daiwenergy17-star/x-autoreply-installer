import json
import os
import sqlite3
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.infrastructure.bus_client import EventBusClient
from THOTH_KHEPRI_X.interfaces.runtime_server import start_server

BUS_BIN = Path("THOTH_KHEPRI_X/infrastructure/event_bus/target/release/thoth_event_bus")


class TestRuntimeEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls.tmpdir.name, "e2e_thoth.db")
        cls.key_path = os.path.join(cls.tmpdir.name, ".founder_key")

        con = sqlite3.connect(cls.db_path)
        con.execute(
            "CREATE TABLE merkle_audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "timestamp TEXT, actor TEXT, action TEXT, hash_signature TEXT)"
        )
        con.execute(
            "INSERT INTO merkle_audit_log (timestamp, actor, action, hash_signature) "
            "VALUES ('2026-11-24', 'legacy', 'old', 'sha256:swarm_auction_verified')"
        )
        con.commit()
        con.close()

        env = os.environ.copy()
        env["THOTH_BUS_ADDR"] = "127.0.0.1:0"
        cls.bus_proc = subprocess.Popen(
            [str(BUS_BIN)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
        )
        ready = cls.bus_proc.stdout.readline().strip()
        _, bus_port_str = ready.split()[1].split(":")
        cls.bus_port = int(bus_port_str)
        cls.bus_client = EventBusClient(port=cls.bus_port)

        cls.httpd, cls.runtime = start_server(
            port=0, db_path=cls.db_path, key_path=cls.key_path, bus_port=cls.bus_port
        )
        cls.http_port = cls.httpd.server_address[1]
        cls.server_thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.runtime._stop_event.set()
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.bus_proc.terminate()
        cls.bus_proc.wait(timeout=3)
        cls.tmpdir.cleanup()

    def _post(self, path: str, body: dict):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.http_port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

    def _get(self, path: str):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.http_port}{path}", timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_full_sovereign_workflow_memory_qx_and_approval(self):
        # 1. OS task stores VERIFIED_FACT in memory
        code, res = self._post("/task/add", {"payload": "Check kernel_info on OPPO"})
        self.assertEqual(code, 200)
        self.assertEqual(res["task_status"], "COMPLETED")

        # 2. Scientific task creates QX hypothesis
        code, res = self._post("/task/add", {"payload": "Propose hypothesis on MT6899 NPU thermal behavior"})
        self.assertEqual(code, 200)
        self.assertEqual(res["task_status"], "COMPLETED")

        # 3. Critical task enters approval queue -> Founder signs & approves via /founder/approve
        code, res = self._post("/task/add", {"payload": "Deploy self-modify engine"})
        self.assertEqual(res["task_status"], "AWAITING_FOUNDER_APPROVAL")

        _, state = self._get("/api/state")
        req = state["approval_requests"][0]
        ctrl = SovereignFounderControl(db_path=self.db_path, key_path=self.key_path)
        sig = ctrl.sign_action(req["action"], req["risk_level"], req["nonce"])

        code, app_res = self._post(
            "/founder/approve",
            {"request_id": req["id"], "nonce": req["nonce"], "signature": sig},
        )
        self.assertEqual(code, 200)
        self.assertEqual(app_res["status"], "APPROVED")

        # 4. Verify Memory, QX, Merkle, and Rust Bus
        _, state = self._get("/api/state")
        self.assertTrue(state["merkle"]["valid"])
        self.assertTrue(len(state["memories"]) >= 1)
        self.assertTrue(len(state["qx_hypotheses"]) >= 1)
        self.assertTrue(state["rust_bus_online"])


    def test_digital_twin_coding_team_and_ambient_endpoints(self):
        code, sim = self._post(
            "/twin/simulate",
            {"scenario_name": "qwen_stress", "model_ram_mb": 1400.0, "concurrent_agents": 4},
        )
        self.assertEqual(code, 200)
        self.assertEqual(sim["epistemic_label"], "PREDICTION")
        self.assertIn("disclaimer", sim)

        code, safe_rev = self._post("/code/review", {"code": "def add(a, b):\n    return a + b\n"})
        self.assertEqual(code, 200)
        self.assertTrue(safe_rev["syntax_ok"])
        self.assertTrue(safe_rev["security_ok"])

        code, bad_rev = self._post("/code/review", {"code": "eval('1+1')"})
        self.assertEqual(code, 200)
        self.assertFalse(bad_rev["security_ok"])
        self.assertTrue(any("BANNED_CALL:eval" in f for f in bad_rev["findings"]))

        _, state = self._get("/api/state")
        self.assertTrue(len(state["digital_twin_runs"]) >= 1)
        self.assertIsInstance(state["ambient_notices"], list)

    def test_grounded_memory_recall_and_verified_backup_endpoint(self):
        self.runtime.memory.store(
            "EPISODIC",
            "SYNTHETIC_DREAM",
            "ActiveDreamer",
            "oppo_kernel",
            "dream about kernel",
            "dream_src",
            confidence=0.45,
        )
        recalled = self.runtime.memory.recall_relevant("What kernel is OPPO running?", include_synthetic=False, limit=3)
        self.assertTrue(len(recalled) >= 1)
        self.assertTrue(all(m["source_type"] != "SYNTHETIC_DREAM" for m in recalled))
        self.assertEqual(recalled[0]["source_type"], "VERIFIED_FACT")

        code, bkp = self._post("/system/backup", {})
        self.assertEqual(code, 200)
        self.assertEqual(bkp["integrity"], "ok")
        self.assertEqual(len(bkp["sha256"]), 64)
        p = Path(bkp["snapshot_path"])
        self.assertTrue(p.exists())
        p.unlink()

    def test_scientific_hub_studio_dream_evolution_and_scheduler(self):
        code, qx_res = self._post(
            "/qx/submit",
            {
                "domain": "ETIR",
                "observation": "Unexplained narrowband pulse",
                "hypothesis_statement": "Candidate check",
                "quality_score": 0.8,
            },
        )
        self.assertEqual(code, 200)
        self.assertEqual(qx_res["etir_classification"], "UNCONFIRMED_OBSERVATION")

        code, svg_res = self._post("/studio/svg", {"title": "<KHEPRI>", "subtitle": "OPPO CPH2811"})
        self.assertEqual(code, 200)
        self.assertIn("&lt;KHEPRI&gt;", svg_res["svg"])

        code, blocked_evo = self._post(
            "/evolution/propose",
            {
                "proposal_id": "evo_bad",
                "target_path": "THOTH_KHEPRI_X/governance/audit.py",
                "rationale": "Bypass",
                "candidate_code": "x = 1\n",
            },
        )
        self.assertEqual(code, 403)

        code, ok_evo = self._post(
            "/evolution/propose",
            {
                "proposal_id": "evo_ok",
                "target_path": "THOTH_KHEPRI_X/core/helper.py",
                "rationale": "Helper",
                "candidate_code": "def ok():\n    return True\n",
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(ok_evo["sandbox_passed"])

        code, sched = self._post("/scheduler/select", {"data_sensitivity": 8})
        self.assertEqual(code, 200)
        self.assertTrue(sched["is_local"])
        self.assertEqual(sched["selected_node"], "oppo_cph2811_local")

        code, dream = self._post("/memory/dream", {})
        self.assertEqual(code, 200)

        _, state = self._get("/api/state")
        self.assertTrue(len(state["creative_artifacts"]) >= 1)
        self.assertTrue(len(state["evolution_proposals"]) >= 1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
