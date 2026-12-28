from __future__ import annotations

import csv
import json
from contextlib import ExitStack
import os
import platform
import queue
import shutil
import sys
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import cv2
except Exception:  # pragma: no cover - optional at import time
    cv2 = None


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    try:
        import numpy as np
        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, np.ndarray):
            return value.tolist()
    except Exception:
        pass
    return str(value)


_ACTIVE_SESSION = None
_ACTIVE_SESSION_LOCK = threading.Lock()


def set_active_session(session) -> None:
    """Register the session that receives high-rate eye-tracking trace events."""
    global _ACTIVE_SESSION
    with _ACTIVE_SESSION_LOCK:
        _ACTIVE_SESSION = session


def get_active_session():
    with _ACTIVE_SESSION_LOCK:
        return _ACTIVE_SESSION


def trace_event(event: str, payload: dict[str, Any] | None = None) -> None:
    """Best-effort non-blocking trace hook used directly by tracking code."""
    session = get_active_session()
    if session is None or not getattr(session, "active", False):
        return
    try:
        session.record_event(event, payload or {})
    except Exception:
        return


class DiagnosticSession:
    """Low-overhead, timestamped diagnostic recorder.

    Snapshots are queued from the Qt thread and written by a background worker.
    The exported ZIP is intentionally human- and machine-readable so a session
    can be correlated with the user's screen recording after it is uploaded.
    """

    # A session is opt-in only; these hard limits protect customer disks.
    MAX_STRUCTURED_BYTES = 12 * 1024 * 1024
    MAX_TIMELINE_BYTES = 4 * 1024 * 1024
    MAX_IMAGES_BYTES = 8 * 1024 * 1024
    MAX_IMAGE_COUNT = 24
    MAX_EVENT_LINE_BYTES = 16 * 1024

    CSV_FIELDS = (
        "timestamp", "elapsed_s", "guided_phase", "eye_control_state",
        "left_fps", "right_fps", "mouth_fps", "osc_hz",
        "left_tracking_hz", "right_tracking_hz",
        "left_pipeline_ms", "right_pipeline_ms",
        "left_processing_ms", "right_processing_ms",
        "left_pupil_seed_roi", "right_pupil_seed_roi",
        "left_gazeml_ms", "right_gazeml_ms",
        "left_confidence", "right_confidence",
        "left_pupil_x", "left_pupil_y", "right_pupil_x", "right_pupil_y",
        "left_look_x", "left_look_y", "right_look_x", "right_look_y",
        "left_closure", "right_closure",
        "left_detector", "right_detector",
        "left_candidate_score", "right_candidate_score",
        "left_lost", "right_lost", "mouth_confidence", "mouth_reliability",
    )

    def __init__(self, app_version: str, root: Path | None = None) -> None:
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        self.base_root = Path(root) if root else local / "Pandora" / "diagnostics"
        self.app_version = str(app_version)
        self.active = False
        self.started_at = 0.0
        self.session_id = ""
        self.session_dir: Path | None = None
        self._queue: queue.Queue = queue.Queue(maxsize=2000)
        self._stop = threading.Event()
        self._writer: threading.Thread | None = None
        self._dropped = 0
        self._snapshot_count = 0
        self._event_count = 0
        self._marker_count = 0
        self._image_bytes = 0
        self._image_count = 0
        self._limit_reached = False
        # The giant timeline.jsonl is disabled by default. Explicit opt-in
        # requires advanced diagnostics to set this environment variable.
        self.enable_timeline = os.getenv("PANDORA_DIAGNOSTIC_TIMELINE", "0") == "1"
        self._last_state: dict[str, Any] = {}
        self.last_export_path: Path | None = None

    def start(self) -> Path:
        if self.active and self.session_dir is not None:
            return self.session_dir
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.session_id = f"PandoraDiagnostic_{stamp}"
        self.session_dir = self.base_root / self.session_id
        self.session_dir.mkdir(parents=True, exist_ok=False)
        (self.session_dir / "problem_snapshots").mkdir()
        self.started_at = time.time()
        self._stop.clear()
        self._dropped = 0
        self._snapshot_count = 0
        self._event_count = 0
        self._marker_count = 0
        self._image_bytes = 0
        self._image_count = 0
        self._limit_reached = False
        self._last_state = {}
        self.active = True
        self._writer = threading.Thread(target=self._writer_loop, name="PandoraDiagnosticWriter", daemon=True)
        self._writer.start()
        self.record_event("session_started", {"version": self.app_version})
        return self.session_dir

    def _put(self, item: tuple[str, Any]) -> None:
        if not self.active:
            return
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            self._dropped += 1

    def record_snapshot(self, snapshot: dict[str, Any]) -> None:
        if not self.active:
            return
        safe = _json_safe(snapshot)
        safe.setdefault("timestamp", time.time())
        safe["elapsed_s"] = max(0.0, float(safe["timestamp"]) - self.started_at)
        self._put(("snapshot", safe))
        self._detect_events(safe)

    def record_event(self, event: str, payload: dict[str, Any] | None = None) -> None:
        if not self.active:
            return
        data = {
            "timestamp": time.time(),
            "elapsed_s": max(0.0, time.time() - self.started_at),
            "event": str(event),
            "payload": _json_safe(payload or {}),
        }
        self._put(("event", data))

    def mark_problem(
        self,
        note: str,
        snapshot: dict[str, Any],
        images: dict[str, Any] | None = None,
    ) -> int:
        if not self.active:
            self.start()
        self._marker_count += 1
        marker_id = self._marker_count
        payload = {
            "marker_id": marker_id,
            "note": str(note or "Problema observado"),
            "snapshot": _json_safe(snapshot),
        }
        self.record_event("problem_marker", payload)
        if images and self.session_dir is not None and cv2 is not None:
            folder = self.session_dir / "problem_snapshots"
            for name, image in images.items():
                if self._image_count >= self.MAX_IMAGE_COUNT or self._image_bytes >= self.MAX_IMAGES_BYTES:
                    break
                try:
                    if image is None or getattr(image, "size", 0) == 0:
                        continue
                    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
                    if not ok or self._image_bytes + int(encoded.nbytes) > self.MAX_IMAGES_BYTES:
                        continue
                    safe_name = "".join(c for c in str(name)[:40] if c.isalnum() or c in "_-")
                    path = folder / f"mark_{marker_id:03d}_{safe_name}.jpg"
                    path.write_bytes(encoded.tobytes())
                    self._image_bytes += int(encoded.nbytes)
                    self._image_count += 1
                except Exception:
                    continue
        return marker_id

    def _detect_events(self, snapshot: dict[str, Any]) -> None:
        eyes = snapshot.get("eyes", {}) or {}
        current = {
            "left_detected": bool((eyes.get("left", {}) or {}).get("pupil_detected")),
            "right_detected": bool((eyes.get("right", {}) or {}).get("pupil_detected")),
            "left_detector": str((eyes.get("left", {}) or {}).get("detector_mode", "")),
            "right_detector": str((eyes.get("right", {}) or {}).get("detector_mode", "")),
            "guided_phase": str(snapshot.get("calibration", {}).get("phase", "")),
        }
        if self._last_state:
            for side in ("left", "right"):
                key = f"{side}_detected"
                if current[key] != self._last_state.get(key):
                    self.record_event(
                        "pupil_acquired" if current[key] else "pupil_lost",
                        {"eye": side},
                    )
                detector_key = f"{side}_detector"
                if current[detector_key] != self._last_state.get(detector_key):
                    self.record_event(
                        "detector_changed",
                        {"eye": side, "detector": current[detector_key]},
                    )
            if current["guided_phase"] != self._last_state.get("guided_phase"):
                self.record_event("calibration_phase", {"phase": current["guided_phase"]})
        self._last_state = current

    @staticmethod
    def _flatten_csv(snapshot: dict[str, Any]) -> dict[str, Any]:
        eyes = snapshot.get("eyes", {}) or {}
        left = eyes.get("left", {}) or {}
        right = eyes.get("right", {}) or {}
        mouth = snapshot.get("mouth", {}) or {}
        osc = snapshot.get("osc", {}) or {}
        cal = snapshot.get("calibration", {}) or {}
        return {
            "timestamp": snapshot.get("timestamp"),
            "elapsed_s": snapshot.get("elapsed_s"),
            "guided_phase": cal.get("phase"),
            "eye_control_state": snapshot.get("eye_control", {}).get("state"),
            "left_fps": left.get("fps"), "right_fps": right.get("fps"),
            "mouth_fps": mouth.get("fps"), "osc_hz": osc.get("hz"),
            "left_tracking_hz": left.get("tracking_hz"),
            "right_tracking_hz": right.get("tracking_hz"),
            "left_pipeline_ms": left.get("pipeline_latency_ms"),
            "right_pipeline_ms": right.get("pipeline_latency_ms"),
            "left_processing_ms": left.get("processing_ms"),
            "right_processing_ms": right.get("processing_ms"),
            "left_pupil_seed_roi": left.get("pupil_seed_roi"),
            "right_pupil_seed_roi": right.get("pupil_seed_roi"),
            "left_gazeml_ms": left.get("gazeml_inference_ms"),
            "right_gazeml_ms": right.get("gazeml_inference_ms"),
            "left_confidence": left.get("confidence"),
            "right_confidence": right.get("confidence"),
            "left_pupil_x": left.get("pupil_x"), "left_pupil_y": left.get("pupil_y"),
            "right_pupil_x": right.get("pupil_x"), "right_pupil_y": right.get("pupil_y"),
            "left_look_x": left.get("look_x"), "left_look_y": left.get("look_y"),
            "right_look_x": right.get("look_x"), "right_look_y": right.get("look_y"),
            "left_closure": left.get("closure"), "right_closure": right.get("closure"),
            "left_detector": left.get("detector_mode"),
            "right_detector": right.get("detector_mode"),
            "left_candidate_score": left.get("best_candidate_score"),
            "right_candidate_score": right.get("best_candidate_score"),
            "left_lost": left.get("lost_frames"), "right_lost": right.get("lost_frames"),
            "mouth_confidence": mouth.get("confidence"),
            "mouth_reliability": mouth.get("reliability"),
        }

    def _writer_loop(self) -> None:
        assert self.session_dir is not None
        with ExitStack() as stack:
            events = stack.enter_context((self.session_dir / "events.jsonl").open("a", encoding="utf-8"))
            metrics = stack.enter_context((self.session_dir / "metrics.csv").open("a", encoding="utf-8", newline=""))
            timeline = (
                stack.enter_context((self.session_dir / "timeline.jsonl").open("a", encoding="utf-8"))
                if self.enable_timeline else None
            )
            writer = csv.DictWriter(metrics, fieldnames=self.CSV_FIELDS)
            if metrics.tell() == 0:
                writer.writeheader()
            # ASCII/UTF-8 sizes include actual JSON bytes, not Python object sizes.
            while not self._stop.is_set() or not self._queue.empty():
                try:
                    kind, payload = self._queue.get(timeout=0.20)
                except queue.Empty:
                    continue
                if self._limit_reached:
                    self._dropped += 1
                    continue
                if kind == "snapshot":
                    writer.writerow(self._flatten_csv(payload))
                    self._snapshot_count += 1
                    if timeline is not None:
                        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
                        if timeline.tell() + len(encoded.encode("utf-8")) <= self.MAX_TIMELINE_BYTES:
                            timeline.write(encoded)
                    if metrics.tell() + events.tell() >= self.MAX_STRUCTURED_BYTES:
                        self._limit_reached = True
                else:
                    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
                    if len(encoded.encode("utf-8")) > self.MAX_EVENT_LINE_BYTES:
                        self._dropped += 1
                        continue
                    if metrics.tell() + events.tell() + len(encoded.encode("utf-8")) >= self.MAX_STRUCTURED_BYTES:
                        self._limit_reached = True
                        self._dropped += 1
                        continue
                    events.write(encoded)
                    self._event_count += 1
                if (self._snapshot_count + self._event_count) % 20 == 0:
                    events.flush(); metrics.flush()
                    if timeline is not None:
                        timeline.flush()

    def stop_and_export(self) -> Path | None:
        if not self.active or self.session_dir is None:
            return self.last_export_path
        self.record_event("session_stopped", {})
        self.active = False
        self._stop.set()
        if self._writer is not None:
            self._writer.join(timeout=4.0)
        ended = time.time()
        manifest = {
            "schema": 1,
            "session_id": self.session_id,
            "app_version": self.app_version,
            "started_at": self.started_at,
            "ended_at": ended,
            "duration_s": max(0.0, ended - self.started_at),
            "snapshots": self._snapshot_count,
            "events": self._event_count,
            "markers": self._marker_count,
            "queue_dropped": self._dropped,
            "hard_cap_reached": bool(self._limit_reached),
            "timeline_enabled": bool(self.enable_timeline),
            "image_bytes": int(self._image_bytes),
            "platform": platform.platform(),
            "python": sys.version,
            "timezone": str(datetime.now().astimezone().tzinfo),
        }
        (self.session_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (self.session_dir / "summary.txt").write_text(
            "\n".join([
                f"Pandora's Wave diagnostic session {self.session_id}",
                f"Version: {self.app_version}",
                f"Duration: {manifest['duration_s']:.1f} s",
                f"Snapshots: {self._snapshot_count}",
                f"Events: {self._event_count}",
                f"Problem markers: {self._marker_count}",
                f"Dropped queue items: {self._dropped}",
                "Private diagnostic data. Review notes and any camera images before sharing.",
            ]) + "\n",
            encoding="utf-8",
        )
        documents = Path.home() / "Documents" / "PandoraDiagnostics"
        documents.mkdir(parents=True, exist_ok=True)
        export_path = documents / f"{self.session_id}.zip"
        with zipfile.ZipFile(export_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in self.session_dir.rglob("*"):
                if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(self.session_dir.resolve()):
                    archive.write(path, path.relative_to(self.session_dir))
        self.last_export_path = export_path
        return export_path
