"""Real local file and UI checks. No hardware, network or user profiles needed."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import Mock, patch
import zipfile

from tools import review_r15


class Distribution(TestCase):
    def test_signed_off_state_cannot_be_inferred_from_build(self):
        errors, hashes = review_r15.legal(review_r15.ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(len(hashes), 10)
        for channel in ("store", "github"):
            gaps = review_r15.pending(review_r15.ROOT, channel, hashes)
            self.assertIn("legal_hold", gaps)
            self.assertIn("unapproved_texts", gaps)
        for p in (review_r15.ROOT / "legal").glob("*_??.txt"):
            self.assertIn("DESCENDANT", p.read_text(encoding="utf-8"))

    def test_no_maintenance_or_unreviewed_runtime(self):
        root = review_r15.ROOT
        self.assertEqual({p.name for p in (root / "runtime/models").iterdir()},
                         {"ritnet_original_fp16.onnx", "babble_205.onnx"})
        for folder in ("firmware", "pandora/firmware", "runtime/live2d", "assets/live2d"):
            self.assertFalse((root / folder).exists(), folder)
        for name in ("new/firmware.bin", "assets/live2d/x", "pandora/firmware/ivy_ota.py",
                     "runtime/models/experimental.onnx", "private/eyes.mp4", "signing.PFX"):
            self.assertTrue(review_r15.restricted(name))

    def test_no_inherited_expression_authorization(self):
        from pandora.expressions.bridge import ExpressionBridge
        with TemporaryDirectory() as folder:
            path = Path(folder) / "expression_output.json"
            path.write_text(json.dumps({"enabled": True, "host": "127.0.0.1", "port": 9018}))
            publisher = ExpressionBridge(Path(folder), "R15")
            self.assertEqual(publisher.publisher_port, 9018)
            self.assertIs(publisher.publisher_enabled, False)

    def test_osc_consent_and_revocation(self):
        from pandora_legacy_v4_1_1 import PandoraApp
        for system in ("ivy", "trinity"):
            ui = Mock()
            ui.camera_system = system
            ui.ft_simulator = None
            ui.osc_snapshot = dict(active=True, left_x=.2, left_y=.2, right_x=.2, right_y=.2,
                                   left_closure=0., right_closure=0.)
            ui.osc_frames_sent = 0
            ui.expression_bridge = None
            ui.ocular_osc_check.isChecked.return_value = False
            ui.osc_sender.enabled = False
            ui.osc_rate_started_at = ui._osc_display_at = time.time()
            ui.vrc_data_check.isChecked.return_value = False
            PandoraApp.send_osc_frame(ui)
            ui.osc_sender.start.assert_not_called()
            ui.osc_sender.send_tracking.assert_not_called()
            ui.vrc_data_check.isChecked.return_value = True
            PandoraApp.send_osc_frame(ui)
            ui.osc_sender.send_tracking.assert_called_once()
            ui.current_ocular_output.assert_not_called()
            if system == "trinity":
                self.assertFalse(ui.osc_sender.send_tracking.call_args.kwargs["native"])
            ui.osc_sender.enabled = True
            ui.vrc_data_check.isChecked.return_value = False
            PandoraApp._set_vrc_permission(ui, False)
            ui.osc_sender.stop.assert_called_once_with(send_inactive=True)
            ui.osc_sender.enabled = False
            PandoraApp.send_osc_frame(ui)
            self.assertEqual(ui.osc_sender.send_tracking.call_count, 1)


class DiagnosticPrivacy(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_images_one_marker_only(self):
        from pandora.ui.diagnostic_window import DiagnosticWindow, SNAPSHOT_LABEL
        from pandora.diagnostics import set_active_session
        import numpy as np
        with TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)), \
                patch.dict(os.environ, LOCALAPPDATA=tmp):
            provider = Mock(return_value={"eye": np.zeros((16, 16), dtype=np.uint8)})
            win = DiagnosticWindow("R15", lambda: {}, provider)
            try:
                for lang, label in SNAPSHOT_LABEL.items():
                    win.set_language(lang)
                    self.assertEqual(win.include_images_once.text(), label)
                win.mark_problem("first")
                provider.assert_not_called()
                win.include_images_once.setChecked(True)
                win.mark_problem("one picture")
                self.assertFalse(win.include_images_once.isChecked())
                win.mark_problem("no more")
                provider.assert_called_once()
                current = win.stop_and_export()
                with zipfile.ZipFile(current) as z:
                    self.assertEqual(sum(s.endswith(".jpg") for s in z.namelist()), 1)
                win.include_images_once.setChecked(True)
                failure = win.export_failure("test", "automatic")
                self.assertNotEqual(current, failure)
                self.assertFalse(win.include_images_once.isChecked())
                with zipfile.ZipFile(failure) as z:
                    self.assertFalse(any(s.endswith(".jpg") for s in z.namelist()))
                provider.assert_called_once()
            finally:
                if win.session.active:
                    win.stop_and_export()
                win.close()
                set_active_session(None)
