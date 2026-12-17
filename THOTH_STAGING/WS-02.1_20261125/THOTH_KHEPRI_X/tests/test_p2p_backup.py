import os
import tempfile
import unittest
from pathlib import Path

from THOTH_KHEPRI_X.governance.audit import append_audit, init_db
from THOTH_KHEPRI_X.infrastructure.p2p_scheduler import ComputeNode, ScheduleRequest, TrustAwareComputeScheduler
from THOTH_KHEPRI_X.security.backup_recovery import create_verified_snapshot


class TestP2PAndBackup(unittest.TestCase):
    def test_scheduler_enforces_local_for_sensitive_and_thermal_bounds(self):
        sched = TrustAwareComputeScheduler()
        nodes = [
            ComputeNode("oppo-cph2811-local", True, True, 10, 75.0, 4200.0, 36.5, False, 0.0),
            ComputeNode("p2p-workstation", False, True, 9, 98.0, 24000.0, 55.0, True, 0.2),
            ComputeNode("untrusted-node", False, False, 10, 99.0, 32000.0, 30.0, True, 0.0),
        ]
        # High sensitivity forces local even if P2P has more RAM/perf
        picked = sched.select_node(ScheduleRequest("t-sec", 1500.0, 7, data_sensitivity=6), nodes)
        self.assertIsNotNone(picked)
        self.assertEqual(picked.node_id, "oppo-cph2811-local")

        # If local is thermally throttled and task is low sensitivity, verified P2P within thermal limit can run? Wait: p2p thermal_c=55 > max 44 -> rejected too!
        hot_nodes = [
            ComputeNode("oppo-cph2811-local", True, True, 10, 75.0, 4200.0, 46.0, False, 0.0),
            ComputeNode("p2p-cool", False, True, 8, 90.0, 8000.0, 38.0, True, 0.1),
        ]
        picked2 = sched.select_node(ScheduleRequest("t-low", 1500.0, 7, data_sensitivity=2), hot_nodes)
        self.assertIsNotNone(picked2)
        self.assertEqual(picked2.node_id, "p2p-cool")

    def test_online_sqlite_snapshot_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "live.db")
            bdir = os.path.join(tmp, "backups")
            init_db(db_path)
            append_audit("Test", "PRE_BACKUP", 1, "ok", db_path=db_path)
            snap = create_verified_snapshot(db_path=db_path, backup_dir=bdir)
            self.assertEqual(snap["integrity"], "ok")
            self.assertEqual(len(snap["sha256"]), 64)
            self.assertTrue(Path(snap["snapshot_path"]).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
