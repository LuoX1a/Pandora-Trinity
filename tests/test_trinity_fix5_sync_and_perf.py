"""Headless tests for synchronized overlays and latest-only frame ownership."""
import ast
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class SynchronizedPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / 'pandora_legacy_v4_1_1.py').read_text('utf-8')
        tree = ast.parse(source)
        method = next(n for n in ast.walk(tree)
                      if isinstance(n, ast.FunctionDef) and n.name == '_ritnet_preview')
        wrapper = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
        from pandora.trinity.ritnet_inference import SEGMENT_COLORS
        ns = dict(cv2=cv2, SEGMENT_COLORS=SEGMENT_COLORS)
        exec(compile(wrapper, 'eye-preview-extracted.py', 'exec'), ns)
        cls.render = ns['_ritnet_preview']

    def test_reject_wrong_frame_identity_and_leave_raw_intact(self):
        model = types.SimpleNamespace(ritnet_latest=None, ritnet_overlay_opacity=0.85)
        source = np.full((40, 60, 3), 88, np.uint8)
        result = {'mask': np.full((20, 30), 3, np.uint8),
                  'roi': (10, 5, 30, 20), 'source_frame': source, 'pupil_frame': None}
        other = source.copy()
        model.ritnet_latest = result
        displayed = type(self).render(model, other)
        self.assertIs(displayed, other)
        np.testing.assert_array_equal(displayed, np.full((40, 60, 3), 88, np.uint8))

    def test_matching_frame_blends_correctly_without_modifying_camera(self):
        model = types.SimpleNamespace(ritnet_latest=None, ritnet_overlay_opacity=0.60)
        original = np.full((40, 60, 3), 88, np.uint8)
        result = {'mask': np.full((20, 30), 3, np.uint8),
                  'roi': (10, 5, 30, 20), 'source_frame': original, 'pupil_frame': None}
        model.ritnet_latest = result
        overlay = type(self).render(model, original)
        self.assertIsNot(overlay, original)
        self.assertFalse(np.array_equal(overlay[12, 20], original[12, 20]))
        self.assertTrue(np.array_equal(overlay[0, 0], original[0, 0]))
        self.assertTrue(np.all(original == 88))

    def test_alpha_zero_has_no_mask_color(self):
        model = types.SimpleNamespace(ritnet_latest=None, ritnet_overlay_opacity=0)
        frame = np.full((40, 60, 3), 88, np.uint8)
        model.ritnet_latest = {'mask': np.full((20, 30), 3, np.uint8),
                               'roi': (10, 5, 30, 20), 'source_frame': frame,
                               'pupil_frame': None}
        np.testing.assert_array_equal(type(self).render(model, frame), frame)

    def test_raw_remains_visible_on_a_rejected_frame(self):
        model = types.SimpleNamespace(ritnet_latest=None, ritnet_overlay_opacity=0.6)
        frame = np.zeros((40, 60, 3), dtype=np.uint8)
        mask = np.zeros((40, 60), dtype=np.uint8)
        mask[8, 10] = 3
        result = {'source_frame': frame, 'roi': (0, 0, 60, 40), 'raw_mask': mask,
                  'mask': np.zeros_like(mask), 'valid': False}
        render = type(self).render
        self.assertIs(render(model, frame, result), frame)
        raw = render(model, frame, result, raw=True)
        self.assertTrue(raw[8, 10].any())
        self.assertEqual(np.count_nonzero(raw.any(axis=2)), 1)
        another_frame = frame.copy()
        self.assertIs(render(model, another_frame, result, raw=True), another_frame)

    def test_worker_is_now_fed_by_camera_and_not_ui_loop(self):
        src = (ROOT / 'pandora_legacy_v4_1_1.py').read_text('utf-8')
        self.assertIn('self.worker.frame_sink = self._submit_ritnet_frame', src)
        self.assertIn('self.ritnet_worker,self.trinity_jeo', src)
        self.assertNotIn('_ritnet_roi', src)
        render_method = src.split('    def _ritnet_preview(self,', 1)[1].split('    def eye_tr(', 1)[0]
        self.assertNotIn('worker.submit(', render_method)
        self.assertIn('self._update_ritnet_display(render_preview)', src)
        self.assertIn('result.get(\'source_frame\') is not frame', render_method)


class WorkerMailboxTests(unittest.TestCase):
    def test_replaced_frames_and_source_identity(self):
        fake_qt = types.ModuleType('PySide6.QtCore')
        fake_qt.QThread = type('QThread', (), {'__init__': lambda self, parent=None: None})
        fake_qt.Signal = lambda *args, **kw: None
        pkg = types.ModuleType('PySide6')
        pkg.QtCore = fake_qt
        with patch.dict(sys.modules, {'PySide6': pkg, 'PySide6.QtCore': fake_qt}):
            from pandora.trinity.ritnet_qt_worker import RITNetEyeWorker
            worker = RITNetEyeWorker()
            a = np.ones((3, 3), dtype=np.uint8)
            b = np.zeros((3, 3), dtype=np.uint8)
            worker.submit(a, 1.0, 10)
            worker.submit(b, 2.0, 11)
            self.assertEqual(worker.replaced, 1)
            self.assertIs(worker._latest[0], b)
            self.assertEqual(worker._latest[2], 11)
        sys.modules.pop('pandora.trinity.ritnet_qt_worker', None)



class SegmentationCleaningTests(unittest.TestCase):
    def test_removes_stray_pixels_but_keeps_iris_and_pupil(self):
        from pandora.trinity.ritnet_inference import suppress_mask_speckles
        mask = np.zeros((240, 320), np.uint8)
        mask[60:180, 70:230] = 1
        mask[95:160, 117:183] = 2
        mask[110:145, 137:160] = 3
        mask[2, 2] = 2
        mask[4, 5] = 3
        mask[215:218, 300:303] = 1
        clean = suppress_mask_speckles(mask)
        self.assertEqual(int(clean[2, 2]), 0)
        self.assertEqual(int(clean[4, 5]), 0)
        self.assertEqual(int(clean[216, 301]), 1)  # 9 px meets the 8 px minimum
        self.assertEqual(int(clean[120, 145]), 3)
        self.assertEqual(int(clean[100, 125]), 2)
        np.testing.assert_array_equal(mask[110:145, 137:160], np.full((35, 23), 3))

class PackagingTests(unittest.TestCase):
    def test_clean_root_and_bootstrap(self):
        bats = sorted(x.name for x in ROOT.glob('*.bat'))
        self.assertEqual(bats, ['PREPARAR_PANDORA_TRINITY.bat'])
        self.assertTrue((ROOT/'tools/windows/ENSURE_DEV_ENV.bat').exists())
        self.assertIn('call "tools\\windows\\ENSURE_DEV_ENV.bat"',
                      (ROOT/'PREPARAR_PANDORA_TRINITY.bat').read_text())
        self.assertTrue((ROOT/'docs/trinity/README.md').exists())

if __name__ == '__main__':
    unittest.main()
