import os
import tempfile
import unittest

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import init_db
from THOTH_KHEPRI_X.qx.domains import DiscoverySubmission, ScientificEcosystemHub


class TestScientificDomains(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "sci.db")
        self.key_path = os.path.join(self.tmpdir.name, ".founder_key")
        init_db(self.db_path)
        self.hub = ScientificEcosystemHub(db_path=self.db_path)
        self.ctrl = SovereignFounderControl(db_path=self.db_path, key_path=self.key_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_etir_and_casi_epistemic_guardrails(self):
        # Unverified anomaly must NOT be labeled verified technosignature or fact
        etir = self.hub.submit_discovery(
            DiscoverySubmission(
                domain="ETIR",
                observation="Unexplained 1420.4 MHz burst in single dish",
                provenance="obs_single_dish",
                quality_score=0.72,
                hypothesis_statement="Possible artificial origin",
                multi_instrument_verified=False,
                natural_explanation_ruled_out=False,
            )
        )
        self.assertEqual(etir["etir_classification"], "UNCONFIRMED_OBSERVATION")
        self.assertEqual(etir["epistemic_label"], "HYPOTHESIS / SPECULATIVE MODEL")

        casi = self.hub.submit_discovery(
            DiscoverySubmission(
                domain="CASI",
                observation="Modified dark-energy halo profile",
                provenance="sim_cosmology_v1",
                quality_score=0.65,
                hypothesis_statement="Alternative gravity term",
            )
        )
        self.assertEqual(casi["epistemic_label"], "HYPOTHESIS / SPECULATIVE MODEL")

    def test_sdei_requires_founder_approval_for_deployment(self):
        nano = self.hub.submit_discovery(
            DiscoverySubmission(
                domain="TSI-NANO",
                observation="Simulated graphene-oxide lattice binding",
                provenance="dft_sim_01",
                quality_score=0.88,
                hypothesis_statement="High thermal conductivity sheet",
            )
        )
        self.assertTrue(nano["safety_review_required"])

        with self.assertRaises(PermissionError):
            self.hub.run_sdei_deployment_gate(nano["hypothesis_id"], self.ctrl)

        sig = self.ctrl.sign_action(f"SDEI_CONTROLLED_IMPL:{nano['hypothesis_id']}", 6, "sdei1")
        res = self.hub.run_sdei_deployment_gate(nano["hypothesis_id"], self.ctrl, nonce="sdei1", signature=sig)
        self.assertTrue(res["deployed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
