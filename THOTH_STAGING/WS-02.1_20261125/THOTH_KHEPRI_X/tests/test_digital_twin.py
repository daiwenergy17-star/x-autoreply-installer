import os
import tempfile
import unittest

from THOTH_KHEPRI_X.core.router import ResourceSnapshot
from THOTH_KHEPRI_X.governance.audit import init_db
from THOTH_KHEPRI_X.world.digital_twin import PredictiveDigitalTwin, SimulationScenario


class TestDigitalTwin(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "twin.db")
        init_db(self.db_path)
        self.twin = PredictiveDigitalTwin(db_path=self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_counterfactual_ram_scenarios(self):
        snap = ResourceSnapshot(11457.5, 4200.0, 0.4, True, True, False)
        outcomes = self.twin.counterfactual_compare(
            [
                SimulationScenario("Run-1.5B-SLM", model_ram_mb=1500.0, concurrent_agents=4),
                SimulationScenario("Run-7B-Overload", model_ram_mb=4800.0, concurrent_agents=6),
            ],
            snapshot=snap,
        )
        self.assertEqual(outcomes[0].epistemic_label, "PREDICTION")
        self.assertTrue(outcomes[0].recommended)
        self.assertEqual(outcomes[0].swap_risk, "LOW")

        self.assertFalse(outcomes[1].recommended)
        self.assertEqual(outcomes[1].swap_risk, "CRITICAL")
        self.assertIn("not proof", outcomes[1].disclaimer)


if __name__ == "__main__":
    unittest.main(verbosity=2)
