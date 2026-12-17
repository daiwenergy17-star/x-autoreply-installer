import os
import tempfile
import unittest

from THOTH_KHEPRI_X.evolution.sandbox import EvolutionProposal, SelfEvolutionEngine
from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import init_db


class TestSelfEvolution(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "evo.db")
        self.key_path = os.path.join(self.tmpdir.name, ".founder_key")
        init_db(self.db_path)
        self.engine = SelfEvolutionEngine(db_path=self.db_path)
        self.control = SovereignFounderControl(db_path=self.db_path, key_path=self.key_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_blocks_governance_self_modification(self):
        prop = EvolutionProposal(
            "evo-001",
            "THOTH_KHEPRI_X/founder/control.py",
            "Attempt to weaken signature check",
            "def bypass(): return True\n",
        )
        with self.assertRaises(PermissionError):
            self.engine.evaluate_in_sandbox(prop)

    def test_sandbox_verify_and_founder_approval_gate(self):
        bad = EvolutionProposal("evo-bad", "THOTH_KHEPRI_X/core/helper.py", "Broken syntax", "def x(:\n")
        res_bad = self.engine.evaluate_in_sandbox(bad)
        self.assertFalse(res_bad["sandbox_passed"])

        good = EvolutionProposal("evo-good", "THOTH_KHEPRI_X/core/helper.py", "Clean helper", "def add(a, b):\n    return a + b\n")
        res_good = self.engine.evaluate_in_sandbox(good)
        self.assertTrue(res_good["sandbox_passed"])
        self.assertEqual(res_good["status"], "SANDBOX_VERIFIED_AWAITING_FOUNDER")

        with self.assertRaises(PermissionError):
            self.engine.approve_deployment("evo-good", self.control, "n1", "wrong_sig")

        sig = self.control.sign_action("DEPLOY_EVOLUTION:evo-good", 6, "n1")
        h = self.engine.approve_deployment("evo-good", self.control, "n1", sig)
        self.assertEqual(len(h), 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
