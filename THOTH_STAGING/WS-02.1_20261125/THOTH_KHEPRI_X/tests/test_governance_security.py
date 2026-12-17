import os
import sqlite3
import tempfile
import unittest

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import append_audit, init_db, verify_merkle_chain
from THOTH_KHEPRI_X.security.os_guard import execute_guarded_os_action


class TestGovernanceAndSecurity(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_thoth.db")
        self.key_path = os.path.join(self.tmpdir.name, ".founder_key")
        init_db(self.db_path)
        self.control = SovereignFounderControl(
            founder_id="FOUNDER_TEST",
            db_path=self.db_path,
            key_path=self.key_path,
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_merkle_chain_and_tamper_detection(self):
        append_audit("Agent-A", "ACT_1", 1, "first", db_path=self.db_path)
        append_audit("Agent-B", "ACT_2", 2, "second", db_path=self.db_path)
        valid, count, _, err = verify_merkle_chain(self.db_path)
        self.assertTrue(valid, err)
        self.assertEqual(count, 2)

        # Simulate DB tampering on row 1
        conn = sqlite3.connect(self.db_path)
        conn.execute("UPDATE merkle_audit_log SET action = 'FORGED' WHERE id = 1")
        conn.commit()
        conn.close()

        valid, _, _, err = verify_merkle_chain(self.db_path)
        self.assertFalse(valid)
        self.assertIn("Tampered record", err)

    def test_level_5_6_requires_valid_hmac_signature(self):
        with self.assertRaises(PermissionError):
            self.control.authorize_action("Agent-X", "DEPLOY_SELF", 6, nonce="n1", signature="bad_sig")

        sig = self.control.sign_action("DEPLOY_SELF", 6, "n1")
        audit_hash = self.control.authorize_action("Agent-X", "DEPLOY_SELF", 6, nonce="n1", signature=sig)
        self.assertEqual(len(audit_hash), 64)

    def test_kill_switch_blocks_execution(self):
        self.control.trigger_kill_switch("Test emergency")
        with self.assertRaises(PermissionError):
            self.control.authorize_action("Agent-A", "READ_DATA", 1)

        sig = self.control.sign_action("RELEASE_KILL_SWITCH", 6, "r1")
        self.control.release_kill_switch("r1", sig)
        h = self.control.authorize_action("Agent-A", "READ_DATA", 1)
        self.assertEqual(len(h), 64)

    def test_os_guard_allowlist_and_injection_block(self):
        res = execute_guarded_os_action("kernel_info", self.control, db_path=self.db_path)
        self.assertTrue(res["ok"])
        self.assertTrue(len(res["output"]) > 0)

        with self.assertRaises(PermissionError):
            execute_guarded_os_action("uptime; rm -rf /", self.control, db_path=self.db_path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
