"""Verify the localized release surfaces without connecting hardware or OSC."""
import ast
import os
from pathlib import Path
from string import Formatter
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pandora.trinity.trinity_text import TEXT
from pandora.trinity.vr_words import COPY as VR, words
from pandora.ui.blink_monitor import COPY as BLINK
from pandora.ui.diagnostic_window import COPY as DIAGNOSTICS
from pandora.ui.expression_studio import _COPY as EXPRESSIONS, CHANNEL_SPECS
from pandora.ui.ft_simulation_window import COPY as SIMULATOR
from pandora.ui.release_text import LOCALIZED, phase_label

ROOT = Path(__file__).resolve().parents[1]
LANGS = {"es", "en", "ja", "zh", "de"}


def fields(text):
    return sorted((name, spec, conv) for _, name, spec, conv in Formatter().parse(text)
                  if name is not None)


class ReleaseLocales(unittest.TestCase):
    def test_all_auxiliary_catalogues_have_matching_keys_and_fields(self):
        for table in (TEXT, BLINK, DIAGNOSTICS, EXPRESSIONS, SIMULATOR):
            self.assertEqual(set(table), LANGS)
            for code, entries in table.items():
                self.assertEqual(entries.keys(), table["en"].keys(), code)
                for key, value in entries.items():
                    self.assertTrue(value.strip(), (code, key))
                    self.assertEqual(fields(value), fields(table["en"][key]), (code, key))

    def test_headset_text_without_implicit_fallback(self):
        for key, entry in VR.items():
            self.assertEqual(set(entry), LANGS, key)
            for lang in LANGS:
                self.assertTrue(entry[lang].strip(), (lang, key))
                self.assertEqual(words(lang)[key], entry[lang])

    def test_display_fields_for_diagnostic_tables(self):
        for lang, entries in TEXT.items():
            for key, size in (("to_flags", 9), ("to_mask", 4), ("to_geometry", 5)):
                self.assertEqual(len(entries[key].split(",")), size, (lang, key))

    def test_classic_and_trinity_release_controls(self):
        self.assertEqual(set(LOCALIZED), LANGS)
        required = {"show_password", "ivy_tune", "ivy_engine", "opacity_tip", "ota_started",
                    "vr_entry", "tracking_tab", "blink_threshold", "debug_frame", "state_restored"}
        for code, entries in LOCALIZED.items():
            self.assertTrue(required <= entries.keys(), code)
            self.assertIn("Pandora Trinity", entries["guide_welcome_title"])
            for key in required:
                self.assertEqual(fields(entries[key]), fields(LOCALIZED["en"][key]), (code, key))
            for spec in CHANNEL_SPECS:
                self.assertIn("sim_" + spec.category, entries, code)

    def test_simulation_and_blink_labels_keep_internal_ids_out_of_view(self):
        source = (ROOT / "pandora/tracking/ft_simulator.py").read_text(encoding="utf8")
        names = {"none", "left_wink", "right_wink", "blink", "OPEN", "CLOSING", "CLOSED", "OPENING"}
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                if any(getattr(t, "attr", "") == "phase" for t in node.targets):
                    names.add(node.value.value)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith("visual_"):
                names.add(node.value)
        for code in LANGS:
            for name in names:
                self.assertNotIn(phase_label(code, name), ("", "—", name), (code, name))

    def test_titles_and_controls_do_not_revert_to_english(self):
        for code in ("de", "ja", "zh"):
            for table, key in ((DIAGNOSTICS, "window"), (SIMULATOR, "start"),
                               (BLINK, "title"), (EXPRESSIONS, "filter")):
                self.assertNotEqual(table[code][key], table["en"][key])
        self.assertEqual(LOCALIZED["de"]["mouth"], "Mund")
        self.assertIn("簡易", LOCALIZED["ja"]["limited_calibration_complete"])
        self.assertIn("模拟", LOCALIZED["zh"]["eye_control_simulation"])
