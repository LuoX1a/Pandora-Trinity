"""Isolated XVERSE VRFaceTracking core.

This module intentionally mirrors the public XVERSE reference pipeline and is
kept separate from Pandora presentation/OSC code so upstream model or pipeline
updates can be absorbed here without rewriting the rest of Pandora.

Upstream: xverse-engine/XVRFaceTracking (Apache-2.0)
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
import time
from typing import Any

import cv2
import numpy as np


XVERSE_MODEL_OUTPUT_NAMES: tuple[str, ...] = (
    "CheekPuff", "CheekSuckLeft", "CheekSuckRight", "NoseSneerLeft", "NoseSneerRight",
    "JawOpen", "JawForward", "JawLeft", "JawRight", "MouthFunnel", "MouthPucker",
    "MouthLeft", "MouthRight", "MouthRollUpper", "MouthRollLower", "MouthShrugUpper",
    "MouthShrugLower", "MouthClose", "MouthSmileLeft", "MouthSmileRight", "MouthFrownLeft",
    "MouthFrownRight", "MouthDimpleLeft", "MouthDimpleRight", "MouthUpperUpLeft",
    "MouthUpperUpRight", "MouthLowerDownLeft", "MouthLowerDownRight", "MouthPressLeft",
    "MouthPressRight", "MouthStretchLeft", "MouthStretchRight",
)


def _smoothing_factor(t_e, cutoff):
    r = 2.0 * np.pi * cutoff * t_e
    return r / (r + 1.0)


def _exponential_smoothing(a, x, x_prev):
    return a * x + (1.0 - a) * x_prev


class XverseOneEuroFilter:
    """One Euro implementation matching the public XVERSE Python reference."""

    def __init__(self, x0, dx0=0.0, min_cutoff=1.0, beta=0.0, d_cutoff=1.0):
        x0 = np.asarray(x0, dtype=np.float32)
        self.data_shape = x0.shape
        self.min_cutoff = np.full(x0.shape, min_cutoff, dtype=np.float32)
        self.beta = np.full(x0.shape, beta, dtype=np.float32)
        self.d_cutoff = np.full(x0.shape, d_cutoff, dtype=np.float32)
        self.x_prev = x0.astype(float)
        self.dx_prev = np.full(x0.shape, dx0, dtype=np.float32)
        self.t_prev = time.time()

    def __call__(self, x):
        x = np.asarray(x, dtype=np.float32)
        t = time.time()
        t_e = t - self.t_prev
        if t_e == 0.0:
            return x.copy()
        elapsed = np.full(x.shape, t_e, dtype=np.float32)
        a_d = _smoothing_factor(elapsed, self.d_cutoff)
        dx = (x - self.x_prev) / elapsed
        dx_hat = _exponential_smoothing(a_d, dx, self.dx_prev)
        cutoff = self.min_cutoff + self.beta * np.abs(dx_hat)
        a = _smoothing_factor(elapsed, cutoff)
        x_hat = _exponential_smoothing(a, x, self.x_prev)
        self.x_prev = x_hat
        self.dx_prev = dx_hat
        self.t_prev = t
        return np.asarray(x_hat, dtype=np.float32)


@dataclass(frozen=True)
class XverseCoreConfig:
    rotation_degrees: float = 0.0
    flip_horizontal: bool = False
    # Pandora enables XVERSE's published OneEuro implementation with the
    # defaults shown in the reference UI.  The algorithm/parameters remain
    # upstream-compatible and live only in this core.
    filter_enabled: bool = True
    min_cutoff: float = 1.0
    beta: float = 0.01
    d_cutoff: float = 1.0
    inference_threads: int = 1
    use_cuda: bool = False


@dataclass
class XverseCoreResult:
    raw: np.ndarray
    output: np.ndarray
    preview: np.ndarray
    roi: tuple[int, int, int, int]
    inference_ms: float


class XverseCore:
    """Small, updateable wrapper around the exact public XVERSE data path."""

    def __init__(self, model_source: Any, config: XverseCoreConfig | None = None):
        self.model_source = model_source
        self.config = config or XverseCoreConfig(
            use_cuda=os.environ.get("PANDORA_XVERSE_CUDA", "0").strip() in {"1", "true", "yes"}
        )
        self.session = None
        self.input_name = ""
        self.providers: list[str] = []
        self.filter: XverseOneEuroFilter | None = None
        self.load_ms = 0.0

    @property
    def ready(self) -> bool:
        return self.session is not None

    def initialize(self):
        started = time.perf_counter()
        import onnxruntime as ort
        try:
            ort.disable_telemetry_events()
        except Exception:
            pass
        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = max(1, int(self.config.inference_threads))
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        try:
            opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        except Exception:
            pass
        opts.enable_mem_pattern = False
        available = list(ort.get_available_providers())
        if self.config.use_cuda and "CUDAExecutionProvider" in available:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        else:
            providers = ["CPUExecutionProvider"] if "CPUExecutionProvider" in available else available
        self.session = ort.InferenceSession(self.model_source, sess_options=opts, providers=providers)
        inputs = self.session.get_inputs()
        if not inputs:
            raise RuntimeError("XVERSE ONNX has no input")
        outputs = {item.name: item for item in self.session.get_outputs()}
        if "arkits" not in outputs:
            raise RuntimeError("XVERSE ONNX does not expose 'arkits'")
        self.input_name = inputs[0].name
        self.providers = list(self.session.get_providers())
        self.filter = None
        self.load_ms = (time.perf_counter() - started) * 1000.0
        return self

    def shutdown(self):
        self.session = None
        self.filter = None

    def reset_filter(self):
        self.filter = None

    @staticmethod
    def sanitize_roi(shape, roi):
        if roi is None or len(shape) < 2:
            return None
        frame_h, frame_w = int(shape[0]), int(shape[1])
        x, y, w, h = (int(round(v)) for v in roi)
        x = max(0, min(x, frame_w - 1))
        y = max(0, min(y, frame_h - 1))
        w = max(1, min(w, frame_w - x))
        h = max(1, min(h, frame_h - y))
        return None if w < 32 or h < 32 else (x, y, w, h)

    def infer(self, frame, roi) -> XverseCoreResult:
        if self.session is None:
            raise RuntimeError("XVERSE core is not initialized")
        selected = self.sanitize_roi(frame.shape, roi)
        if selected is None:
            raise RuntimeError("Invalid XVERSE ROI")
        x, y, w, h = selected
        roi_img = frame[y:y + h, x:x + w]
        if roi_img.size == 0:
            raise RuntimeError("Empty XVERSE ROI")
        if roi_img.ndim == 2:
            roi_img = cv2.cvtColor(roi_img, cv2.COLOR_GRAY2BGR)
        elif roi_img.ndim == 3 and roi_img.shape[2] == 4:
            roi_img = cv2.cvtColor(roi_img, cv2.COLOR_BGRA2BGR)

        rotation = float(self.config.rotation_degrees)
        if rotation:
            rows, cols, _ = roi_img.shape
            center = (cols / 2.0, rows / 2.0)
            rotation_matrix = cv2.getRotationMatrix2D(center, rotation, 1.0)
            avg_color = np.average(np.average(roi_img, axis=0), axis=0)
            ar, ag, ab = (float(v) for v in avg_color[:3])
            rotated = cv2.warpAffine(
                roi_img, rotation_matrix, (cols, rows), borderMode=cv2.BORDER_CONSTANT,
                borderValue=(ar + 10.0, ag + 10.0, ab + 10.0),
            )
        else:
            rotated = roi_img

        image = cv2.resize(rotated, (256, 256))
        if self.config.flip_horizontal:
            image = cv2.flip(image, 1)
        # Exact reference preprocessing: BGR HWC -> float32 CHW -> /255 -> NCHW -> *2-1.
        tensor = image.astype(np.float32)
        tensor = np.transpose(tensor, (2, 0, 1)) / 255.0
        tensor = np.expand_dims(tensor, axis=0)
        tensor = tensor * 2.0 - 1.0
        tensor = np.ascontiguousarray(tensor, dtype=np.float32)

        started = time.perf_counter()
        output = self.session.run(["arkits"], {self.input_name: tensor})[0]
        inference_ms = (time.perf_counter() - started) * 1000.0
        arr = np.asarray(output, dtype=np.float32).reshape(-1)
        if arr.size < 32:
            raise RuntimeError(f"XVERSE returned {arr.size} values; expected 32")
        raw = np.clip(arr[:32], 0.0, 1.0).astype(np.float32)
        filtered = raw
        if self.config.filter_enabled:
            if self.filter is None or self.filter.data_shape != raw.shape:
                self.filter = XverseOneEuroFilter(
                    raw,
                    min_cutoff=self.config.min_cutoff,
                    beta=self.config.beta,
                    d_cutoff=self.config.d_cutoff,
                )
                filtered = raw.copy()
            else:
                filtered = self.filter(raw)
        filtered = np.clip(filtered, 0.0, 1.0).astype(np.float32)
        return XverseCoreResult(raw=raw, output=filtered, preview=rotated, roi=selected, inference_ms=inference_ms)
