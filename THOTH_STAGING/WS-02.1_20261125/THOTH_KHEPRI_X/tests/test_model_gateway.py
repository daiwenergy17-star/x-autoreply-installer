import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from THOTH_KHEPRI_X.core.model_gateway import LlamaCliProvider, ModelGateway, ModelProvider
from THOTH_KHEPRI_X.core.router import ResourceSnapshot
from THOTH_KHEPRI_X.governance.audit import init_db


class DummyLocalProvider(ModelProvider):
    def generate(self, prompt: str, model_path=None, max_tokens: int = 256) -> str:
        return f"LOCAL_LLM_OK({Path(model_path).name}): {prompt[:30]}"


class TestModelGateway(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "mg.db")
        init_db(self.db_path)
        self.model_file = Path(self.tmpdir.name) / "tiny_test.gguf"
        self.model_file.write_bytes(b"GGUF_MOCK_WEIGHTS_V1")
        self.gateway = ModelGateway(db_path=self.db_path, provider=DummyLocalProvider())

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_supply_chain_hash_and_tamper_block(self):
        self.gateway.register_model(
            model_id="qwen-test-1b",
            provider="llama_cli",
            file_path=str(self.model_file),
            license_name="Apache-2.0",
            min_ram_mb=1200.0,
        )
        ok_snap = ResourceSnapshot(11457.5, 4500.0, 0.2, True, False, False)
        res = self.gateway.generate("Analyze MT6899", model_id="qwen-test-1b", snapshot=ok_snap)
        self.assertEqual(res.provider, "DummyLocalProvider")
        self.assertIn("LOCAL_LLM_OK(tiny_test.gguf)", res.text)

        # Tamper model weights -> must reject
        self.model_file.write_bytes(b"CORRUPTED_WEIGHTS")
        with self.assertRaises(PermissionError):
            self.gateway.generate("Analyze MT6899", model_id="qwen-test-1b", snapshot=ok_snap)

    def test_ram_guard_triggers_symbolic_fallback(self):
        self.gateway.register_model(
            model_id="qwen-3b",
            provider="llama_cli",
            file_path=str(self.model_file),
            license_name="Apache-2.0",
            min_ram_mb=2800.0,
        )
        low_snap = ResourceSnapshot(11457.5, 950.0, 1.5, True, False, False)
        res = self.gateway.generate("Check RAM limit", model_id="qwen-3b", snapshot=low_snap)
        self.assertEqual(res.provider, "SymbolicFallbackProvider(RAM_GUARD)")


    def test_llama_cli_provider_single_turn_and_output_cleaning(self):
        sample_stdout = (
            "\n\nLoading model... \n\n"
            "build      : b1-4af4bb6\n"
            "available commands:\n"
            "  /exit or Ctrl+C     stop or exit\n\n"
            "> State 2 rules\n"
            "1. Local execution first.\n"
            "2. Cryptographic audit trail.\n\n"
            "[ Prompt: 55.0 t/s | Generation: 22.0 t/s ]\n"
            "Exiting...\n"
        )
        provider = LlamaCliProvider(binary_path="/fake/llama-cli")
        with patch("THOTH_KHEPRI_X.core.model_gateway.subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = sample_stdout
            mock_run.return_value.stderr = ""
            out = provider.generate("State 2 rules", model_path="/fake/qwen.gguf", max_tokens=64)

        called_argv = mock_run.call_args[0][0]
        self.assertIn("-st", called_argv)
        self.assertIn("--simple-io", called_argv)
        self.assertIn("--no-show-timings", called_argv)
        self.assertEqual(mock_run.call_args.kwargs.get("shell"), False)
        self.assertEqual(
            out,
            "1. Local execution first.\n2. Cryptographic audit trail.",
        )

    def test_llama_cli_clean_output_without_banner(self):
        self.assertEqual(
            LlamaCliProvider._clean_output("  Clean direct reply\nExiting...\n", "Hi"),
            "Clean direct reply",
        )

    def test_primary_model_lookup_and_prefer_server_ram_guard(self):
        self.assertIsNone(self.gateway.get_primary_model_id())
        self.gateway.register_model(
            model_id="qwen2.5-1.5b",
            provider="llama_cli",
            file_path=str(self.model_file),
            license_name="Apache-2.0",
            min_ram_mb=1600.0,
        )
        self.assertEqual(self.gateway.get_primary_model_id(), "qwen2.5-1.5b")
        low_snap = ResourceSnapshot(11457.5, 900.0, 1.0, True, True, False)
        res = self.gateway.generate("Test", model_id="qwen2.5-1.5b", snapshot=low_snap, prefer_server=True)
        self.assertEqual(res.provider, "SymbolicFallbackProvider(RAM_GUARD)")

if __name__ == "__main__":
    unittest.main(verbosity=2)
