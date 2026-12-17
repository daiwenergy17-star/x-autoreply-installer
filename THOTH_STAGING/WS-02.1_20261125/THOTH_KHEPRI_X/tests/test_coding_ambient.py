import unittest

from THOTH_KHEPRI_X.agents.coding_team import THOTHCodingTeam
from THOTH_KHEPRI_X.core.ambient import AmbientProactiveEngine
from THOTH_KHEPRI_X.core.router import ResourceSnapshot


class TestCodingAndAmbient(unittest.TestCase):
    def test_coding_team_ast_security_review(self):
        team = THOTHCodingTeam()
        unsafe = team.review_python_code("import subprocess\nsubprocess.run('ls', shell=True)\neval('1+1')\n")
        self.assertTrue(unsafe.syntax_ok)
        self.assertFalse(unsafe.security_ok)
        self.assertFalse(unsafe.ready_for_founder_approval)
        self.assertTrue(any("shell=True" in f for f in unsafe.findings))
        self.assertTrue(any("eval" in f for f in unsafe.findings))

        safe = team.review_python_code("def square(x: int) -> int:\n    return x * x\n")
        self.assertTrue(safe.syntax_ok)
        self.assertTrue(safe.security_ok)
        self.assertTrue(safe.ready_for_founder_approval)

    def test_ambient_non_intrusive_cooldown(self):
        engine = AmbientProactiveEngine(cooldown_seconds=60.0)
        low_snap = ResourceSnapshot(11457.5, 1100.0, 0.8, True, True, False)

        first = engine.evaluate(low_snap, merkle_valid=True, pending_approvals=1, now=100.0)
        self.assertEqual(len(first), 2)

        # Within cooldown -> suppressed (non-intrusive)
        suppressed = engine.evaluate(low_snap, merkle_valid=True, pending_approvals=1, now=120.0)
        self.assertEqual(len(suppressed), 0)

        # After cooldown -> allowed again
        after = engine.evaluate(low_snap, merkle_valid=True, pending_approvals=1, now=165.0)
        self.assertEqual(len(after), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
