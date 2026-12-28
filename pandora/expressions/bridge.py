"""Runtime output/recording service for Pandora Expression Protocol v1."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import threading
import time
from typing import Any

from .protocol import CHANNEL_SPECS, PEP_OSC_ROOT, PEP_VERSION, build_manifest

try:
    from pythonosc.udp_client import SimpleUDPClient
    from pythonosc.osc_bundle_builder import OscBundleBuilder, IMMEDIATELY
    from pythonosc.osc_message_builder import OscMessageBuilder
except Exception:  # pragma: no cover - dependency is bundled in releases
    SimpleUDPClient = None
    OscBundleBuilder = None
    OscMessageBuilder = None
    IMMEDIATELY = 1


class ExpressionBridge:
    """Publish PEP OSC and record mocap frames without touching tracking logic."""

    def __init__(self, state_directory: Path, pandora_version: str) -> None:
        self.state_directory = Path(state_directory)
        self.capture_directory = self.state_directory / "expression_captures"
        self.config_path = self.state_directory / "expression_output.json"
        self.pandora_version = str(pandora_version)
        self._lock = threading.RLock()
        self.latest_snapshot: dict[str, Any] = {}

        self.publisher_enabled = False
        self.publisher_host = "127.0.0.1"
        self.publisher_port = 9015
        self.publisher_hz = 60
        self.publisher_error = ""
        self._publisher_client = None
        self._last_publish_mono = 0.0
        self._published_frames = 0

        self.recording = False
        self.recording_format = ""
        self.recording_path: Path | None = None
        self.recording_error = ""
        self._record_file = None
        self._csv_writer = None
        self._record_started_mono = 0.0
        self._record_frames = 0

        self._load_config()

    @property
    def pythonosc_available(self) -> bool:
        return SimpleUDPClient is not None

    def _load_config(self) -> None:
        try:
            if not self.config_path.is_file():
                return
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            # A saved network destination is not a standing permission.
            self.publisher_enabled = False
            self.publisher_host = str(data.get("host", "127.0.0.1") or "127.0.0.1")
            self.publisher_port = max(1, min(65535, int(data.get("port", 9015))))
            self.publisher_hz = max(1, min(120, int(data.get("hz", 60))))
        except Exception:
            self.publisher_enabled = False

    def _save_config(self) -> None:
        try:
            self.state_directory.mkdir(parents=True, exist_ok=True)
            payload = {
                "protocol": "PEP",
                "version": PEP_VERSION,
                "enabled": False,
                "host": self.publisher_host,
                "port": int(self.publisher_port),
                "hz": int(self.publisher_hz),
            }
            temp = self.config_path.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(self.config_path)
        except Exception:
            pass

    def configure_publisher(self, enabled: bool, host: str, port: int, hz: int) -> None:
        with self._lock:
            self.publisher_enabled = bool(enabled)
            self.publisher_host = str(host or "127.0.0.1").strip() or "127.0.0.1"
            self.publisher_port = max(1, min(65535, int(port)))
            self.publisher_hz = max(1, min(120, int(hz)))
            self.publisher_error = ""
            self._publisher_client = None
            self._last_publish_mono = 0.0
            if self.publisher_enabled and SimpleUDPClient is None:
                self.publisher_enabled = False
                self.publisher_error = "python-osc is unavailable"
            self._save_config()

    def _ensure_client(self):
        if self._publisher_client is None and SimpleUDPClient is not None:
            self._publisher_client = SimpleUDPClient(self.publisher_host, self.publisher_port)
        return self._publisher_client

    def _publish(self, snapshot: dict[str, Any], now_mono: float) -> None:
        if not self.publisher_enabled:
            return
        interval = 1.0 / max(1.0, float(self.publisher_hz))
        if self._last_publish_mono and now_mono - self._last_publish_mono < interval:
            return
        client = self._ensure_client()
        if client is None:
            self.publisher_error = "python-osc is unavailable"
            return
        try:
            channels = dict(snapshot.get("channels", {}) or {})
            if OscBundleBuilder is not None and OscMessageBuilder is not None:
                bundle = OscBundleBuilder(IMMEDIATELY)
                def add(address, value):
                    message = OscMessageBuilder(address=address)
                    message.add_arg(value)
                    bundle.add_content(message.build())
                add(f"{PEP_OSC_ROOT}/status/eye_active", bool(snapshot.get("eye_active", False)))
                add(f"{PEP_OSC_ROOT}/status/face_active", bool(snapshot.get("face_active", False)))
                add(f"{PEP_OSC_ROOT}/status/frame", int(self._published_frames))
                for spec in CHANNEL_SPECS:
                    entry = dict(channels.get(spec.name, {}) or {})
                    add(spec.osc_address, float(entry.get("value", spec.neutral)))
                client.send(bundle.build())
            else:
                client.send_message(f"{PEP_OSC_ROOT}/status/eye_active", bool(snapshot.get("eye_active", False)))
                client.send_message(f"{PEP_OSC_ROOT}/status/face_active", bool(snapshot.get("face_active", False)))
                client.send_message(f"{PEP_OSC_ROOT}/status/frame", int(self._published_frames))
                for spec in CHANNEL_SPECS:
                    entry = dict(channels.get(spec.name, {}) or {})
                    client.send_message(spec.osc_address, float(entry.get("value", spec.neutral)))
            self._published_frames += 1
            self._last_publish_mono = now_mono
            self.publisher_error = ""
        except Exception as error:
            self.publisher_error = str(error)
            self._publisher_client = None

    def default_capture_path(self, format_name: str) -> Path:
        self.capture_directory.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        suffix = ".csv" if format_name.lower() == "csv" else ".jsonl"
        return self.capture_directory / f"Pandora_FaceCapture_{stamp}{suffix}"

    def start_recording(self, path: str | os.PathLike[str], format_name: str) -> Path:
        with self._lock:
            self.stop_recording()
            fmt = str(format_name or "").lower()
            if fmt not in {"csv", "jsonl"}:
                raise ValueError("Recording format must be csv or jsonl")
            output = Path(path).expanduser()
            output.parent.mkdir(parents=True, exist_ok=True)
            self._record_file = output.open("w", encoding="utf-8", newline="")
            self.recording = True
            self.recording_format = fmt
            self.recording_path = output
            self.recording_error = ""
            self._record_started_mono = time.monotonic()
            self._record_frames = 0
            if fmt == "csv":
                fields = ["frame", "timestamp_unix", "elapsed_s", "eye_active", "face_active"]
                fields.extend(spec.name for spec in CHANNEL_SPECS)
                self._csv_writer = csv.DictWriter(self._record_file, fieldnames=fields)
                self._csv_writer.writeheader()
            else:
                header = {
                    "type": "pandora_expression_capture_header",
                    "protocol": "Pandora Expression Protocol",
                    "protocol_version": PEP_VERSION,
                    "pandora_version": self.pandora_version,
                    "manifest": build_manifest(self.pandora_version),
                }
                self._record_file.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
                self._record_file.flush()
            return output

    def _record(self, snapshot: dict[str, Any], now_mono: float) -> None:
        if not self.recording or self._record_file is None:
            return
        try:
            channels = dict(snapshot.get("channels", {}) or {})
            if self.recording_format == "csv":
                row: dict[str, Any] = {
                    "frame": self._record_frames,
                    "timestamp_unix": f"{float(snapshot.get('timestamp_unix', time.time())):.6f}",
                    "elapsed_s": f"{max(0.0, now_mono - self._record_started_mono):.6f}",
                    "eye_active": int(bool(snapshot.get("eye_active", False))),
                    "face_active": int(bool(snapshot.get("face_active", False))),
                }
                for spec in CHANNEL_SPECS:
                    row[spec.name] = f"{float(dict(channels.get(spec.name, {}) or {}).get('value', spec.neutral)):.6f}"
                assert self._csv_writer is not None
                self._csv_writer.writerow(row)
            else:
                payload = dict(snapshot)
                payload["type"] = "frame"
                payload["frame"] = self._record_frames
                payload["elapsed_s"] = max(0.0, now_mono - self._record_started_mono)
                self._record_file.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
            self._record_frames += 1
            if self._record_frames % 30 == 0:
                self._record_file.flush()
        except Exception as error:
            self.recording_error = str(error)
            self.stop_recording()

    def stop_recording(self) -> None:
        with self._lock:
            handle = self._record_file
            self._record_file = None
            self._csv_writer = None
            self.recording = False
            self.recording_format = ""
            if handle is not None:
                try:
                    handle.flush()
                    handle.close()
                except Exception:
                    pass

    def process(self, snapshot: dict[str, Any]) -> None:
        """Consume one canonical frame. Safe to call at Pandora's OSC cadence."""
        now_mono = time.monotonic()
        with self._lock:
            self.latest_snapshot = dict(snapshot or {})
            self._publish(self.latest_snapshot, now_mono)
            self._record(self.latest_snapshot, now_mono)

    def export_manifest(self, path: str | os.PathLike[str]) -> Path:
        output = Path(path).expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(build_manifest(self.pandora_version), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return output

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "publisher_enabled": bool(self.publisher_enabled),
                "publisher_host": self.publisher_host,
                "publisher_port": int(self.publisher_port),
                "publisher_hz": int(self.publisher_hz),
                "publisher_error": self.publisher_error,
                "published_frames": int(self._published_frames),
                "recording": bool(self.recording),
                "recording_format": self.recording_format,
                "recording_path": str(self.recording_path or ""),
                "recording_frames": int(self._record_frames),
                "recording_error": self.recording_error,
                "pythonosc_available": self.pythonosc_available,
            }

    def close(self) -> None:
        self.stop_recording()
        self._save_config()
