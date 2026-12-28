"""GazeML ELG runtime used as Pandora Hybrid Eye semantic anchor.

This module intentionally implements only the ELG inference graph required for
iris tracking. It does not depend on TensorFlow 1.x. Weights are loaded from a checksum-locked HDF5 tensor artifact. Source builds
may read the development file directly; compiled releases read identical bytes
from Pandora's encrypted model bundle. Preprocessing/interpretation stay close
to the original GazeML eye-region model.

Hybrid Eye uses this backend only as a low-frequency advisory iris reference.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import io
import os
import time

import cv2
import numpy as np

try:
    import h5py
    import torch
    import torch.nn.functional as F
except Exception:  # optional debug dependency
    h5py = None
    torch = None
    F = None

# Two independent PyTorch eye workers previously allowed each inference to fan
# out across every CPU core, causing severe oversubscription. Hybrid Eye now
# serializes both eyes through one shared model; one intra-op thread is the
# conservative default for this small 180x108 graph. Developers can override it
# with PANDORA_GAZEML_CPU_THREADS for benchmarking.
if torch is not None:
    try:
        _cpu_threads = max(1, int(os.environ.get("PANDORA_GAZEML_CPU_THREADS", "1")))
        torch.set_num_threads(_cpu_threads)
    except Exception:
        pass


@dataclass
class GazeMLResult:
    available: bool = False
    lid_points: tuple = ()
    iris_points: tuple = ()
    iris_center: tuple | None = None
    eyeball_center: tuple | None = None
    lid_confidence: float = 0.0
    iris_confidence: float = 0.0
    eyeopen_proxy: float = 0.0
    blink_features: tuple = ()
    inference_ms: float = 0.0
    reason: str = ""


class _WeightStore:
    def __init__(self, h5_source: str | Path | bytes | bytearray | memoryview):
        # Release builds receive GazeML from Pandora's encrypted in-memory model
        # bundle. Source/development builds may still pass the loose H5 path.
        # Keep the BytesIO alive for as long as h5py owns the file handle.
        self._buffer = None
        if isinstance(h5_source, (bytes, bytearray, memoryview)):
            self._buffer = io.BytesIO(bytes(h5_source))
            self.f = h5py.File(self._buffer, "r")
        else:
            self.f = h5py.File(str(h5_source), "r")
        self._conv = {}
        self._bn = {}
        self._device_conv = {}
        self._device_bn = {}

    def conv(self, name, device="cpu"):
        if name not in self._conv:
            g = self.f[name][name]
            k = np.array(g["kernel:0"], dtype=np.float32)
            b = np.array(g["bias:0"], dtype=np.float32)
            w = torch.from_numpy(np.transpose(k, (3, 2, 0, 1))).contiguous()
            self._conv[name] = (w, torch.from_numpy(b))
        key = (name, str(device))
        if key not in self._device_conv:
            w, b = self._conv[name]
            self._device_conv[key] = (w.to(device), b.to(device))
        return self._device_conv[key]

    def bn(self, name, device="cpu"):
        if name not in self._bn:
            g = self.f[name][name]
            self._bn[name] = tuple(
                torch.from_numpy(np.array(g[x], dtype=np.float32))
                for x in ["gamma:0", "beta:0", "moving_mean:0", "moving_variance:0"]
            )
        key = (name, str(device))
        if key not in self._device_bn:
            self._device_bn[key] = tuple(value.to(device) for value in self._bn[name])
        return self._device_bn[key]


class _ELGFunctional:
    def __init__(self, h5path):
        self.ws = _WeightStore(h5path)
        self.eps = 1e-3

    def conv(self, x, name, stride=1, padding="same"):
        w, b = self.ws.conv(name, x.device)
        kh, kw = w.shape[-2:]
        if padding == "same":
            ih, iw = x.shape[-2:]
            oh = (ih + stride - 1) // stride
            ow = (iw + stride - 1) // stride
            ph = max((oh - 1) * stride + kh - ih, 0)
            pw = max((ow - 1) * stride + kw - iw, 0)
            pt = ph // 2
            pb = ph - pt
            pl = pw // 2
            pr = pw - pl
            x = F.pad(x, (pl, pr, pt, pb))
        return F.conv2d(x, w, b, stride=stride)

    def bn(self, x, name):
        gamma, beta, mean, var = self.ws.bn(name, x.device)
        return F.batch_norm(
            x,
            mean,
            var,
            gamma,
            beta,
            training=False,
            momentum=0.99,
            eps=self.eps,
        )

    @staticmethod
    def pool(x):
        ih, iw = x.shape[-2:]
        ph = (2 - ih % 2) % 2
        pw = (2 - iw % 2) % 2
        x = F.pad(x, (0, pw, 0, ph), value=float("-inf"))
        return F.max_pool2d(x, 2, 2)

    def residual(self, x, f, name):
        num_in = x.shape[1]
        c = F.relu(self.bn(x, name + "_conv1_BatchNorm"))
        c = self.conv(c, name + "_conv1")
        c = F.relu(self.bn(c, name + "_conv2_BatchNorm"))
        c = self.conv(c, name + "_conv2")
        c = F.relu(self.bn(c, name + "_conv3_BatchNorm"))
        c = self.conv(c, name + "_conv3")
        s = x if num_in == f else self.conv(x, name + "_skip")
        return c + s

    def hourglass(self, x, steps, f, name, depth=1):
        prefix = name + f"_depth{depth}"
        up1 = self.residual(x, f, prefix + "_up1_1")
        low1 = self.pool(x)
        low1 = self.residual(low1, f, prefix + "_low1_1")
        if steps > 1:
            low2 = self.hourglass(low1, steps - 1, f, prefix, depth + 1)
        else:
            low2 = self.residual(low1, f, prefix + "_low2_1")
        low3 = self.residual(low2, f, prefix + "_low3_1")
        up2 = F.interpolate(low3, size=up1.shape[-2:], mode="bicubic", align_corners=True)
        return up1 + up2

    def after(self, x_prev, x_now, name, merge=True):
        prefix = name + "_after"
        x_now = self.residual(x_now, 64, prefix + "_after_hg_1")
        x_now = self.conv(x_now, prefix)
        x_now = F.relu(self.bn(x_now, prefix + "_BatchNorm"))
        h = self.conv(x_now, prefix + "_hmap")
        x_next = x_now
        if merge:
            x_h = self.conv(h, name + "_merge_h")
            x_next = x_next + x_prev + x_h
        return x_next, h

    @torch.no_grad() if torch is not None else (lambda fn: fn)
    def __call__(self, x):
        x = self.conv(x, "hourglass_pre", stride=3)
        x = F.relu(self.bn(x, "hourglass_pre_BatchNorm"))
        x = self.residual(x, 128, "hourglass_pre_res1")
        x = self.residual(x, 64, "hourglass_pre_res2")
        x_prev = x
        h = None
        for i in range(1, 4):
            name = f"hourglass_hg_{i}"
            hg = self.hourglass(x, 4, 64, name)
            x, h = self.after(x_prev, hg, name, merge=(i < 3))
            x_prev = x
        return h


def _landmarks_from_heatmaps(hm, beta=100.0):
    n, c, h, w = hm.shape
    z = hm.reshape(n, c, -1) * beta
    z = z - z.amax(dim=-1, keepdim=True)
    p = torch.softmax(z, dim=-1)
    ys = torch.linspace(0, 1, h, device=hm.device)
    xs = torch.linspace(0, 1, w, device=hm.device)
    gy, gx = torch.meshgrid(ys, xs, indexing="ij")
    gx = gx.reshape(-1)
    gy = gy.reshape(-1)
    lx = (p * gx).sum(-1) * (w - 1) + 0.5
    ly = (p * gy).sum(-1) * (h - 1) + 0.5
    return torch.stack([lx, ly], dim=-1)


def _confidence_from_heatmaps(hm):
    return hm.amax(dim=(-2, -1))


class GazeMLEyeBackend:
    INPUT_W = 180
    INPUT_H = 108

    def __init__(self, weights_source: str | Path | bytes | bytearray | memoryview):
        self.weights_path = None
        self.weights_source = weights_source
        self.ready = False
        self.last_error = ""
        self.model = None
        self.device = "cpu"
        if torch is None or h5py is None:
            self.last_error = "Faltan dependencias GazeML: torch / h5py"
            return
        if isinstance(weights_source, (bytes, bytearray, memoryview)):
            if not bytes(weights_source):
                self.last_error = "Bundle GazeML vacío"
                return
            source_for_model = bytes(weights_source)
        else:
            self.weights_path = Path(weights_source)
            if not self.weights_path.is_file():
                self.last_error = f"Pesos GazeML no encontrados: {self.weights_path}"
                return
            source_for_model = self.weights_path
        try:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self.model = _ELGFunctional(source_for_model)
            # Prewarm lazily-loaded H5 tensors now so the first live frame does
            # not look like a camera stall.
            dummy = torch.zeros((1, 1, self.INPUT_H, self.INPUT_W), dtype=torch.float32, device=self.device)
            _ = self.model(dummy)
            self.ready = True
        except Exception as exc:
            self.last_error = str(exc)
            self.model = None

    @staticmethod
    def _polygon_area(points):
        if points is None or len(points) < 3:
            return 0.0
        return abs(float(cv2.contourArea(np.asarray(points, dtype=np.float32))))

    @staticmethod
    def _prepare_eye(roi_bgr: np.ndarray, side: str):
        if roi_bgr is None or getattr(roi_bgr, "size", 0) == 0:
            raise ValueError("ROI vacío")
        gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY) if roi_bgr.ndim == 3 else roi_bgr.copy()
        gray = cv2.equalizeHist(gray)
        input_img = cv2.resize(gray, (GazeMLEyeBackend.INPUT_W, GazeMLEyeBackend.INPUT_H), interpolation=cv2.INTER_AREA)
        flip = str(side).lower().startswith("left")
        if flip:
            input_img = np.fliplr(input_img).copy()
        normalized = input_img.astype(np.float32) / 255.0 * 2.0 - 1.0
        return normalized, flip, roi_bgr.shape[:2]

    def _decode_one(self, hm_one, flip: bool, roi_shape, inference_ms: float) -> GazeMLResult:
        landmarks = (_landmarks_from_heatmaps(hm_one[None])[0].detach().cpu().numpy() * 3.0)
        conf = _confidence_from_heatmaps(hm_one[None])[0].detach().cpu().numpy()
        if flip:
            landmarks[:, 0] = self.INPUT_W - landmarks[:, 0]

        rh, rw = roi_shape
        mapped = np.empty_like(landmarks, dtype=np.float32)
        mapped[:, 0] = landmarks[:, 0] / float(self.INPUT_W) * rw
        mapped[:, 1] = landmarks[:, 1] / float(self.INPUT_H) * rh

        lid = mapped[:8]
        iris = mapped[8:16]
        iris_center = mapped[16]
        eyeball_center = mapped[17]
        lid_w = max(float(np.ptp(lid[:, 0])), 1e-6)
        lid_h = float(np.ptp(lid[:, 1])) / lid_w
        lid_area = self._polygon_area(lid) / max(1.0, lid_w * lid_w)
        iris_area = self._polygon_area(iris) / max(1.0, lid_w * lid_w)
        iris_lid_ratio = float(np.clip(iris_area / max(lid_area, 1e-4), 0.0, 8.0))
        eyeopen_proxy = float(np.clip(0.55 * lid_area * 4.5 + 0.45 * lid_h * 2.0, 0.0, 1.5))
        blink_features = (float(lid_h), float(lid_area), iris_lid_ratio)
        return GazeMLResult(
            available=True,
            lid_points=tuple((float(x), float(y)) for x, y in lid),
            iris_points=tuple((float(x), float(y)) for x, y in iris),
            iris_center=(float(iris_center[0]), float(iris_center[1])),
            eyeball_center=(float(eyeball_center[0]), float(eyeball_center[1])),
            lid_confidence=float(np.mean(conf[:8])),
            iris_confidence=float(np.mean(conf[8:16])),
            eyeopen_proxy=eyeopen_proxy,
            blink_features=blink_features,
            inference_ms=float(inference_ms),
        )

    def infer_batch(self, items) -> list[GazeMLResult]:
        """Infer one or two eye ROIs in one network pass.

        The model is fully convolutional across the batch dimension. Pairing the
        latest left/right frames reduces duplicated graph overhead while keeping
        each eye's own ROI geometry and handedness mapping.
        """
        items = list(items or ())
        if not items:
            return []
        if not self.ready or self.model is None:
            reason = self.last_error or "GazeML no disponible"
            return [GazeMLResult(reason=reason) for _ in items]
        prepared = []
        try:
            for roi_bgr, side in items:
                prepared.append(self._prepare_eye(roi_bgr, side))
            batch_np = np.stack([entry[0] for entry in prepared], axis=0)[:, None, :, :]
            tensor = torch.from_numpy(batch_np).to(self.device)
            # channels_last is a small but measurable win for the CPU path on
            # this graph and does not alter numerical output.
            if self.device == "cpu":
                tensor = tensor.contiguous(memory_format=torch.channels_last)
            started = time.perf_counter()
            hm = self.model(tensor)
            if self.device == "cuda":
                torch.cuda.synchronize()
            total_ms = (time.perf_counter() - started) * 1000.0
            per_eye_ms = total_ms / max(1, len(items))
            return [
                self._decode_one(hm[index], prepared[index][1], prepared[index][2], per_eye_ms)
                for index in range(len(items))
            ]
        except Exception as exc:
            self.last_error = str(exc)
            return [GazeMLResult(reason=self.last_error) for _ in items]

    def infer(self, roi_bgr: np.ndarray, side: str) -> GazeMLResult:
        results = self.infer_batch(((roi_bgr, side),))
        return results[0] if results else GazeMLResult(reason="GazeML no devolvió resultado")
