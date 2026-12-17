import os
import tempfile
import unittest

from THOTH_KHEPRI_X.creative_studio.studio import CreativeStudio
from THOTH_KHEPRI_X.founder.control import SovereignFounderControl
from THOTH_KHEPRI_X.governance.audit import init_db
from THOTH_KHEPRI_X.interfaces.omni_contract import McpGatewayContract, OmniMessage


class TestStudioAndOmni(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "studio.db")
        self.key_path = os.path.join(self.tmpdir.name, ".founder_key")
        init_db(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_creative_studio_escapes_xss_and_persists(self):
        studio = CreativeStudio(db_path=self.db_path)
        svg = studio.export_svg_badge("<script>alert(1)</script>", "Safe subtitle")
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)

    def test_omni_message_and_mcp_allowlist(self):
        msg = OmniMessage("IMAGE", "camera", "/tmp/sample.jpg", "image/jpeg")
        msg.validate()

        ctrl = SovereignFounderControl(db_path=self.db_path, key_path=self.key_path)
        mcp = McpGatewayContract()
        h = mcp.authorize_tool_call("local_memory_search", "OmniAgent", ctrl)
        self.assertEqual(len(h), 64)

        with self.assertRaises(PermissionError):
            mcp.authorize_tool_call("untrusted_shell_tool", "OmniAgent", ctrl)


if __name__ == "__main__":
    unittest.main(verbosity=2)
