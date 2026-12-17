import os
import tempfile
import unittest

from THOTH_KHEPRI_X.governance.audit import init_db
from THOTH_KHEPRI_X.memory.fabric import CognitiveMemoryFabric
from THOTH_KHEPRI_X.qx.research import QXDiscoveryEngine


class TestMemoryAndQX(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "mqx.db")
        init_db(self.db_path)
        self.mem = CognitiveMemoryFabric(self.db_path)
        self.qx = QXDiscoveryEngine(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_memory_separates_verified_fact_from_synthetic_dream(self):
        self.mem.store(
            "SEMANTIC", "VERIFIED_FACT", "Audit", "oppo_soc",
            "CPH2811 uses MT6899", "phase0_oppo_audit.py", 0.99
        )
        self.mem.store(
            "SEMANTIC", "SYNTHETIC_DREAM", "Dreamer", "oppo_soc",
            "MT6899 speculative thermal curve", "dream_cycle", 0.55
        )
        all_hits = self.mem.recall("MT6899", verified_only=False)
        fact_hits = self.mem.recall("MT6899", verified_only=True)
        self.assertEqual(len(all_hits), 2)
        self.assertEqual(len(fact_hits), 1)
        self.assertEqual(fact_hits[0]["source_type"], "VERIFIED_FACT")

    def test_qx_epistemic_lifecycle_and_falsification(self):
        ev_id = self.qx.record_evidence("ETIR", "Narrowband spike at 1420 MHz", "raw_obs_01", 0.78)
        hyp_id = self.qx.propose_hypothesis("ETIR", "Candidate technosignature", [ev_id], uncertainty=0.65)
        hyp = self.qx.get_hypothesis(hyp_id)
        self.assertEqual(hyp["epistemic_stage"], "HYPOTHESIS")

        stage = self.qx.run_falsification(hyp_id, contradicted=True, notes="Matched terrestrial RFI satellite pass")
        self.assertEqual(stage, "FALSIFIED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
