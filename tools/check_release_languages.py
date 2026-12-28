"""Run from the development environment with no cameras, OSC client or headset."""
import json
import os
from pathlib import Path
from string import Formatter
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


def fields(value):
    return sorted((key, spec, conversion) for _, key, spec, conversion in Formatter().parse(value)
                  if key is not None)


def check(app, window, guide, system, language):
    from pandora.trinity.vr_words import words
    from pandora.ui.release_text import LOCALIZED

    window.tabs.setCurrentIndex(0)
    window.apply_language(language)
    window.update_slow_ui()
    window.update_discovery_label()
    window.update_osc_avatar_card()
    window.update_ritnet_diagnostics()
    window.update_calibration_quality_summary()
    tr = window.tr
    labels = LOCALIZED[language]
    english = window.translations["en"]
    assert english.keys() == window.translations[language].keys()
    for key in english:
        assert fields(tr(key)) == fields(english[key]), (language, key)
        assert tr(key).strip() or key == "future_control_tooltip", (language, key)
    cues = words(language)
    for key, value in cues.items():
        assert tr("vr_" + key) == value, (language, key)

    for i in range(window.tabs.count()):
        if not window.tabs.isTabVisible(i):
            continue
        window.tabs.setCurrentIndex(i)
        for section in range(2 if i == 2 else 1):
            if i == 2:
                window.tracking_sections.setCurrentIndex(section)
            window.refresh_visible_tab()
            window.update_user_view()
            window.resource_monitor.refresh()
            app.processEvents()
    guide.steps = guide.IVY_STEPS if system == "ivy" else guide.TRINITY_STEPS
    for index in range(len(guide.steps)):
        guide.index = index
        guide._refresh()
        for widget in (guide.title_label, guide.body_label):
            text = widget.text()
            assert text and not text.startswith(("guide_", "to_")), (system, language, index)
            assert "Wave" not in text

    sim = window.ft_simulation_window
    diag = window.diagnostic_window
    blink = window.blink_monitor_window
    studio = window.expression_studio_window
    assert sim.language == diag.language == blink.language == studio.language == language
    assert sim.title_label.text() == sim.tr("title")
    assert diag.start_button.text() == diag.tr("start")
    assert diag.tr("pupil") in diag._format_snapshot(window.diagnostic_snapshot())
    blink.refresh()
    assert blink.title.text() == blink.tr("title")
    assert studio.filter_label.text() == studio.copy["filter"]
    for i in range(1, studio.category_combo.count()):
        group = studio.category_combo.itemData(i)
        assert studio.category_combo.itemText(i) == labels["sim_" + group]
    assert not hasattr(window, "ivy_firmware_panel")
    assert window.legal_status.text() == window.legal_ui_tr("status")
    assert all(b.text() == window.legal_ui_tr(k) for k,b in window.legal_buttons.items())
    assert window.vrc_data_check.text() == tr("to_permission")
    assert window.vrc_data_help.text() == tr("to_scope")
    assert not window.vrc_data_check.isChecked()
    from PySide6.QtWidgets import QComboBox, QDialog, QMessageBox, QTextBrowser
    opened = []
    def inspect(dialog):
        view = dialog.findChild(QTextBrowser)
        assert view is not None
        body = view.toPlainText()
        if key == "third_party":
            combo = dialog.findChild(QComboBox, "thirdPartySelector")
            assert combo is not None and combo.count() >= 12
            for file, expected in (("licenses/MIT_RITNET.txt", "MIT License"),
                                   ("BABBLE_205_LICENSE.txt", "Apache License"),
                                   ("licenses/Qt/LGPL-3.0-only.txt", "LESSER GENERAL PUBLIC LICENSE")):
                idx = combo.findText(file)
                assert idx > 0, file
                combo.setCurrentIndex(idx)
                assert expected in view.toPlainText()
        else:
            assert "PANDORA TRINITY" in body and "New Horizons" not in body
            assert "DESCENDANT" in body and ("MÉXICO" if language == "es" else "MEXICO") in body
            if language not in {"es", "en"}:
                assert window.legal_ui_tr("fallback") in body
        opened.append(key)
    with patch.object(QDialog, "exec", inspect), patch.object(QMessageBox, "warning", side_effect=AssertionError):
        for key in window.legal_buttons:
            window.open_legal_document(key)
    assert len(opened) == 6
    assert window.ivy_tune_title.text() == tr("ivy_tune")
    assert window.wifi_password_reveal.toolTip() == tr("show_password")
    assert window.ritnet_opacity_slider.toolTip() == tr("opacity_tip")
    assert window.tabs.tabText(2).endswith(tr("tracking_tab"))
    assert window.url_title.text() == tr("to_ivy_streams" if system == "ivy" else "to_streams")
    for eye in (window.left_eye, window.right_eye):
        assert eye.threshold_label.text().startswith(eye.eye_tr("threshold"))
        lab = eye.semantic_debug_window
        assert lab.input_label.text() == labels["debug_frame"]
        assert lab.info_label.text() == labels["debug_wait"]
        assert tr("to_" + eye.eye_role) in lab.windowTitle()
    window._show_save_state("state_restored", "AppData")
    assert window.state_label.text() == tr("state_restored") + " · AppData"
    return dict(system=system, language=language, catalog=len(english), headset_strings=len(cues),
                guide_steps=len(guide.steps), documents=len(opened), result="OK")


def run():
    import main  # Initialize the same desktop settings as a standard launch.
    import pandora_legacy_v4_1_1 as lib
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    with (
        patch.object(lib.VRChatOscListener, "start"),
        patch.object(lib.PandoraOscSender, "start"),
        patch.object(lib.DiscoveryWorker, "start"),
        patch.object(lib.PandoraApp, "send_osc_frame"),
        patch.object(lib.PandoraApp, "automatic_provisioning_tick"),
        patch.object(lib.PandoraSerialWorker, "start"),
        patch.object(lib.PandoraApp, "_connect_ivy_sources"),
        patch.object(lib.PandoraApp, "_connect_trinity_sources"),
    ):
        window = lib.PandoraApp()
        try:
            for panel in (window.left_eye, window.right_eye, window.mouth_panel):
                panel.set_ip_and_connect = Mock()
            window.resize(1450, 950)
            window.show()
            window.set_advanced_options_enabled(True)
            window.ft_simulation_window = lib.FTSimulationWindow(window, window)
            window.blink_monitor_window = lib.BlinkMonitorWindow(window, window)
            window.diagnostic_window = lib.DiagnosticWindow(
                window.pandora_version, window.diagnostic_snapshot, window.diagnostic_images, window)
            window.expression_studio_window = lib.ExpressionStudioWindow(
                window.expression_bridge, window.current_language, window)
            guide = lib.PandoraOnboardingGuide(window, window)
            guide.timer.stop()
            guide.hide()
            for eye in (window.left_eye, window.right_eye):
                eye.semantic_debug_window = lib.SemanticEyeDebugWindow(eye.eye_role)
            results = []
            for system in ("ivy", "trinity"):
                window.select_camera_system(system)
                for language in ("en", "es", "ja", "de", "zh"):
                    results.append(check(app, window, guide, system, language))
            print(json.dumps(results, indent=2))
        finally:
            window._force_quit = True
            window.close()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run this check without -O.")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with TemporaryDirectory(ignore_cleanup_errors=True) as isolated:
        os.environ["LOCALAPPDATA"] = isolated
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        run()
