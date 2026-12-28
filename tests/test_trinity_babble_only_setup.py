"""Regression barriers for Trinity Windows preparation and Babble-only runtime."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "pandora_legacy_v4_1_1.py").read_text(encoding="utf-8")

class TrinityBabbleOnlySetupTests(unittest.TestCase):
    def test_babble_is_fixed_in_both_modes(self):
        self.assertIn('self.active_mouth_backend_name = "babble"', MAIN)
        self.assertIn('self.mouth_panel.select_mouth_backend("babble")', MAIN)
        self.assertNotIn('"xverse"', MAIN)
        self.assertNotIn('XverseONNXMouthBackend', MAIN)
        self.assertNotIn('self.xverse_mouth', MAIN)

    def test_xverse_weights_and_backend_are_not_shipped(self):
        for name in (
            "runtime/models/xverse_face.onnx",
            "pandora/tracking/xverse_onnx_backend.py",
            "pandora/tracking/providers/xverse_onnx_provider.py",
            "pandora/core/xverse_model_setup.py",
            "pandora/core/xverse_lock.py",
        ):
            self.assertFalse((ROOT / name).exists(), name)
        bootstrap = (ROOT / "pandora/core/application.py").read_text(encoding="utf-8")
        self.assertNotIn("ensure_model_with_ui", bootstrap)

    def test_gpu_environment_is_pinned_and_not_cpu(self):
        base = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        gpu = (ROOT / "requirements-trinity-gpu.txt").read_text(encoding="utf-8")
        self.assertNotIn("onnxruntime>=", base)
        self.assertIn("onnxruntime-gpu[cuda,cudnn]==1.23.2", gpu)
        bat = (ROOT / "tools/windows/ENSURE_DEV_ENV.bat").read_text(encoding="ascii")
        self.assertIn("shared_runtime.py",bat)
        shared = (ROOT / "tools/shared_runtime.py").read_text(encoding="utf8")
        self.assertIn("diagnose_trinity_engines.py",shared)
        self.assertNotIn("pip uninstall",bat)
        self.assertNotIn('"uninstall"',shared)
        self.assertIn("venv",shared)
        self.assertTrue((ROOT / "PREPARAR_PANDORA_TRINITY.bat").exists())

    def test_tracking_error_does_not_widen_window(self):
        self.assertIn("self.eye_engine_status_label.setWordWrap(True)", MAIN)
        self.assertIn("self.eye_engine_status_label.setSizePolicy(QSizePolicy.Ignored", MAIN)
        self.assertIn("self.eye_engine_status_label.setToolTip(status[:2000])", MAIN)
        self.assertNotIn('setText(f"Motor ocular · RITNet: {status}")', MAIN)

if __name__ == "__main__": unittest.main()
