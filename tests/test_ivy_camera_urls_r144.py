"""Exercise the Settings rows without opening sockets or using the system clipboard."""
import os
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QLineEdit, QPushButton

from pandora.trinity.trinity_text import TEXT
from pandora_legacy_v4_1_1 import PandoraApp


class CameraPanel:
    _ivy_camera_roles = PandoraApp._ivy_camera_roles
    camera_stream_url = PandoraApp.camera_stream_url
    refresh_camera_links = PandoraApp.refresh_camera_links
    copy_camera_url = PandoraApp.copy_camera_url
    expire_stale_modules = PandoraApp.expire_stale_modules
    _refresh_module_from_live_video = PandoraApp._refresh_module_from_live_video
    update_discovery_label = refresh_camera_links

    def __init__(self):
        self.camera_system = "ivy"
        self.advanced_options_enabled = True
        self.trinity_links_panel = QFrame()
        self.url_title = QLabel(self.trinity_links_panel)
        self.url_titles = {k: QLabel(self.trinity_links_panel) for k in self._ivy_camera_roles}
        self.trinity_url_labels = {k: (QLineEdit(self.trinity_links_panel), QPushButton(self.trinity_links_panel))
                                   for k in self._ivy_camera_roles}
        self.discovered_modules = {}
        self.ivy_last_known_modules = {}
        self.trinity_device = {"sources": {k: {"url": f"http://192.168.5.31/api/v1/public/streams/{k}.mjpeg"}
                                           for k in self._ivy_camera_roles}}
        self.live = set()
        self.left_eye = None

    def _role_has_recent_video(self, role):
        return role in self.live

    def refresh_ivy_firmware_controls(self):
        pass

    def tr(self, key):
        return TEXT["es"].get(key, key)


class CameraUrls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ui = CameraPanel()
        self.addCleanup(self.ui.trinity_links_panel.close)

    def row(self, slot, url):
        field, button = self.ui.trinity_url_labels[slot]
        self.assertEqual(field.text(), url)
        self.assertEqual(button.isEnabled(), bool(url))
        with patch.object(QApplication, "clipboard") as clipboard:
            self.ui.copy_camera_url(slot)
            if url:
                clipboard.return_value.setText.assert_called_once_with(url)
            else:
                clipboard.assert_not_called()

    def test_independent_modules_and_new_dhcp_address(self):
        ui = self.ui
        ui.discovered_modules = {"RIGHT_EYE": {"ip": "10.0.0.3"}, "LEFT_EYE": {"ip": "10.0.0.2"},
                                 "MOUTH": {"ip": "10.0.0.4", "url": "http://invalid/"}}
        ui.refresh_camera_links()
        self.row("eye1", "http://10.0.0.2:81/stream")
        self.row("eye2", "http://10.0.0.3:81/stream")
        self.row("mouth", "http://10.0.0.4:81/stream")
        field = ui.trinity_url_labels["eye1"][0]
        field.selectAll()
        ui.refresh_camera_links()
        self.assertTrue(field.hasSelectedText())
        ui.discovered_modules["LEFT_EYE"]["ip"] = "10.0.0.12"
        ui.refresh_camera_links()
        self.row("eye1", "http://10.0.0.12:81/stream")

    def test_missing_or_invalid_hosts_never_copy(self):
        ui = self.ui
        ui.ivy_last_known_modules["LEFT_EYE"] = {"ip": "10.0.0.2"}
        ui.discovered_modules = {"MOUTH": {"ip": "192.168.1.2:81/fake"}, "RIGHT_EYE": {"ip": "127.0.0.1"}}
        ui.refresh_camera_links()
        for slot in ui.trinity_url_labels:
            self.row(slot, "")

    def test_expiry_checks_video_even_when_clicking_between_ticks(self):
        ui = self.ui
        ui.discovered_modules["LEFT_EYE"] = {"ip": "10.0.0.2", "last_seen": time.time()-20}
        ui.live.add("LEFT_EYE")
        ui.refresh_camera_links()
        self.row("eye1", "http://10.0.0.2:81/stream")
        ui.live.clear()
        ui.discovered_modules["LEFT_EYE"]["last_seen"] = time.time()-20
        with patch.object(QApplication, "clipboard") as clipboard:
            ui.copy_camera_url("eye1")
            clipboard.assert_not_called()
        self.row("eye1", "")

    def test_profile_isolation_and_advanced_visibility(self):
        ui = self.ui
        ui.camera_system = "trinity"
        ui.live.add("LEFT_EYE")
        ui.ivy_last_known_modules["LEFT_EYE"] = {"ip": "10.0.0.2"}
        self.assertFalse(ui._refresh_module_from_live_video("LEFT_EYE"))
        ui.refresh_camera_links()
        for slot in ui.trinity_url_labels:
            self.row(slot, f"http://192.168.5.31/api/v1/public/streams/{slot}.mjpeg")
        ui.camera_system = "ivy"
        ui.refresh_camera_links()
        for slot in ui.trinity_url_labels:
            self.row(slot, "")
        self.assertFalse(ui.trinity_links_panel.isHidden())
        ui.advanced_options_enabled = False
        ui.refresh_camera_links()
        self.assertTrue(ui.trinity_links_panel.isHidden())

    def test_ivy_heading_and_mouth_are_localized(self):
        for lang in ("es", "en", "ja", "zh", "de"):
            self.ui.tr = TEXT[lang].get
            self.ui.refresh_camera_links()
            self.assertIn("IVY", self.ui.url_title.text())
            self.assertEqual(self.ui.url_titles["mouth"].text(), TEXT[lang]["to_mouth"])
