"""Dependency-free phase-1 tests for public Trinity discovery and log limits."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

from pandora.trinity.discovery import DISCOVERY_QUERY, normalize_trinity, safe_lan_ip
from pandora.diagnostics.session import DiagnosticSession


def announcement():
    return {
        'boot_id': 'test', 'protocol': 'PANDORA_HELLO', 'product': 'TRINITY',
        'device_id': 'IVY-MK4-A27C1372C5CA', 'device_name': 'Pandora IVY 72C5CA',
        'connected': True, 'firmware_version': '0.3.3', 'camera_count': 3,
        'capabilities': {'public_video': True},
        'sources': [
            {'id': kind, 'present': True, 'usb_route': route,
             'stream': {'public_endpoint': f'/api/v1/public/streams/{kind}.mjpeg'}}
            for kind, route in [('mouth','1.2'),('eye1','1.3'),('eye2','1.4')]
        ]
    }


class TrinityProtocolTests(unittest.TestCase):
    def test_discovery_request(self):
        self.assertEqual(DISCOVERY_QUERY, b'PANDORA_DISCOVER/1')

    def test_successful_normalization(self):
        msg = normalize_trinity(announcement(), '192.168.1.13')
        self.assertEqual(msg['host'], '192.168.1.13')
        self.assertEqual(set(msg['sources']), {'mouth','eye1','eye2'})
        self.assertEqual(msg['sources']['eye1']['url'], 'http://192.168.1.13/api/v1/public/streams/eye1.mjpeg')

    def test_legacy_esp_is_not_trinity(self):
        self.assertIsNone(normalize_trinity({'pandora':'discovery','module':'LEFT_EYE'},'192.168.1.11'))

    def test_spoofed_url_never_used(self):
        msg = announcement()
        msg['ip'] = '192.168.1.99'
        msg['sources'][0]['stream']['public_endpoint'] = 'http://attacker.example/bad'
        self.assertIsNone(normalize_trinity(msg, '192.168.1.13'))

    def test_reject_partial_camera_appliance(self):
        msg = announcement()
        msg['sources'] = msg['sources'][:2]
        self.assertIsNone(normalize_trinity(msg, '192.168.1.13'))

    def test_reject_loopback_and_public_ip(self):
        for host in ['127.0.0.1','8.8.8.8','169.254.1.5','not-an-ip','::1']:
            self.assertIsNone(safe_lan_ip(host))

    def test_trinity_refuses_missing_public_video(self):
        msg = announcement()
        msg['capabilities']['public_video'] = False
        self.assertIsNone(normalize_trinity(msg,'192.168.1.13'))


class DiagnosticSafetyTests(unittest.TestCase):
    def test_timeline_disabled_and_bounded_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.pop('PANDORA_DIAGNOSTIC_TIMELINE', None)
            try:
                session = DiagnosticSession('1.5.4e', root=Path(tmp))
                session.MAX_STRUCTURED_BYTES = 2000
                session.MAX_EVENT_LINE_BYTES = 1600
                self.assertFalse(session.enable_timeline)
                path = session.start()
                for i in range(300):
                    session.record_snapshot({'timestamp':time.time(),'calibration':{},'eyes':{},'mouth':{},'osc':{},'extra':'x'*500})
                from unittest.mock import patch
                with patch('pathlib.Path.home', return_value=Path(tmp)):
                    session.stop_and_export()
                self.assertFalse((path / 'timeline.jsonl').exists())
                self.assertTrue((path / 'metrics.csv').is_file())
                self.assertTrue((path / 'events.jsonl').is_file())
                self.assertLess((path / 'metrics.csv').stat().st_size + (path / 'events.jsonl').stat().st_size, 4000)
                self.assertTrue((path / 'manifest.json').is_file())
            finally:
                if old is not None: os.environ['PANDORA_DIAGNOSTIC_TIMELINE'] = old


if __name__ == '__main__':
    unittest.main()
