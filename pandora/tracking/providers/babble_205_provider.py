"""Project Babble 2.0.5 ONNX adapter (laboratory distribution only).

The precise v2.0.5 upstream model and 45-channel OSC ordering are retained;
no PySimpleGUI, camera thread, or upstream OSC socket is started. Pandora owns
input orientation/ROI and VRChat output. Weights' commercial rights remain
subject to upstream confirmation; see third_party/BABBLE_205_REVIEW.md.
"""
from __future__ import annotations

import time
from pathlib import Path
import cv2
import numpy as np

from pandora.tracking.face_frame import FaceFrame
from pandora.tracking.provider_base import FaceTrackingProvider, ProviderDiagnostics, ProviderState

# Directly transcribed from ProjectBabble-2.0.5/BabbleApp/osc.py, output_osc.
BABBLE_205_NAMES = (
    "CheekPuffLeft", "CheekPuffRight", "CheekSuckLeft", "CheekSuckRight",
    "JawOpen", "JawForward", "JawLeft", "JawRight", "NoseSneerLeft",
    "NoseSneerRight", "MouthFunnel", "MouthPucker", "MouthLeft", "MouthRight",
    "MouthRollUpper", "MouthRollLower", "MouthShrugUpper", "MouthShrugLower",
    "MouthClose", "MouthSmileLeft", "MouthSmileRight", "MouthFrownLeft",
    "MouthFrownRight", "MouthDimpleLeft", "MouthDimpleRight",
    "MouthUpperUpLeft", "MouthUpperUpRight", "MouthLowerDownLeft",
    "MouthLowerDownRight", "MouthPressLeft", "MouthPressRight",
    "MouthStretchLeft", "MouthStretchRight", "TongueOut", "TongueUp",
    "TongueDown", "TongueLeft", "TongueRight", "TongueRoll", "TongueBendDown",
    "TongueCurlUp", "TongueSquish", "TongueFlat", "TongueTwistLeft", "TongueTwistRight",
)
assert len(BABBLE_205_NAMES) == 45

class Babble205MouthProvider(FaceTrackingProvider):
    name = "ProjectBabble2.0.5"
    version = "Project Babble v2.0.5 (upstream ONNX 45)"

    def __init__(self, project_root=None, model_path=None, initialize=True):
        self.project_root = Path(project_root or Path(__file__).resolve().parents[3])
        self.model_path = Path(model_path or self.project_root / "runtime" / "models" / "babble_205.onnx")
        self._session = None
        self._input_name = None
        self._output_name = None
        self._state = ProviderState.CREATED
        self._message = "No inicializado"
        self._providers = ()
        self._load_ms = 0.0
        self._infer_ms = 0.0
        self._frames = 0
        self._previous = None
        self._previous_at = 0.0
        if initialize: self.initialize()

    @property
    def profile_loaded(self):
        return self._session is not None

    def initialize(self):
        if self._session is not None:
            return self.diagnostics()
        start = time.perf_counter()
        if not self.model_path.is_file():
            self._state = ProviderState.UNAVAILABLE
            self._message = "Modelo Babble 2.0.5 no encontrado"
            return self.diagnostics()
        try:
            from pandora.trinity.gpu_runtime import configure_gpu_runtime
            configure_gpu_runtime()
            import onnxruntime as ort
            # Use the same CUDA/cuDNN wheel-installed DLLs as RITNet.
            preload = getattr(ort, "preload_dlls", None)
            if callable(preload):
                try:preload(directory="")
                except Exception:pass  # Error is reported by InferenceSession below.
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 2
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            available = set(ort.get_available_providers())
            preferred = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider") if p in available]
            options = [{'cudnn_conv_algo_search':'HEURISTIC'} if p == "CUDAExecutionProvider" else {} for p in preferred]
            self._session = ort.InferenceSession(str(self.model_path), sess_options=opts, providers=preferred, provider_options=options)
            self._session.disable_fallback()
            self._input_name = self._session.get_inputs()[0].name
            self._output_name = self._session.get_outputs()[0].name
            self._providers = tuple(self._session.get_providers())
            self._state = ProviderState.READY
            self._message = "Babble 2.0.5 listo"
        except Exception as error:
            self._session = None
            self._state = ProviderState.ERROR
            self._message = f"Babble no disponible: {error}"
        self._load_ms = (time.perf_counter() - start) * 1000
        return self.diagnostics()

    def shutdown(self):
        self._session = None
        self._previous = None
        self._state = ProviderState.STOPPED

    def reset_session_alignment(self):
        self._previous = None

    def diagnostics(self):
        return ProviderDiagnostics(name=self.name, state=self._state,
            available=self.profile_loaded, version=self.version, message=self._message,
            model_path=str(self.model_path), load_ms=self._load_ms,
            details={"profile_loaded": self.profile_loaded, "providers": self._providers,
                "output_channels": 45, "last_inference_ms": self._infer_ms, "average_inference_ms": self._infer_ms,
                "last_confidence": 0.0, "last_signal_health": 0.0,
                "headset": "IVY MKIV / Trinity", "frames": self._frames})

    @staticmethod
    def default_roi_for_shape(shape):
        h,w=shape[:2]
        return (0,0,int(w),int(h))

    def auto_roi_for_frame(self, frame):
        return self.default_roi_for_shape(frame.shape)

    def process(self, frame):
        return self.process_frame(frame, self.default_roi_for_shape(frame.shape))

    @staticmethod
    def prepare_input(frame, roi):
        if frame is None or frame.size == 0:
            raise ValueError("Fotograma de boca vacío")
        h,w=frame.shape[:2]
        x,y,rw,rh=map(int, roi or (0,0,w,h))
        x=max(0,min(x,w-1));y=max(0,min(y,h-1))
        rw=max(1,min(rw,w-x));rh=max(1,min(rh,h-y))
        if rw<20 or rh<20: raise ValueError("ROI de boca demasiado pequeño")
        crop=frame[y:y+rh,x:x+rw]
        gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY) if crop.ndim==3 else crop
        # Exact v2.0.5 BabbleApp/utils/image_transforms.py normalization:
        # cv2 resize to 256², float32 /255, NCHW [1,1,256,256].
        gray=cv2.resize(gray,(256,256),interpolation=cv2.INTER_AREA)
        return np.ascontiguousarray(gray.astype(np.float32)[None,None,:,:]/255.0),(x,y,rw,rh)

    @staticmethod
    def decode_output(output):
        vector=np.asarray(output, dtype=np.float32).reshape(-1)
        if vector.size!=45 or not np.all(np.isfinite(vector)):
            raise ValueError(f"Modelo Babble no devolvió 45 coeficientes válidos: {vector.size}")
        return np.clip(vector,0,1)

    def process_frame(self, frame, roi, auto_recenter=False):
        timestamp=time.time()
        if not self.profile_loaded:
            return FaceFrame(timestamp=timestamp, provider=self.name, message=self._message)
        try:
            array, actual_roi=self.prepare_input(frame,roi)
            started=time.perf_counter()
            prediction=self._session.run([self._output_name],{self._input_name:array})[0]
            vector=self.decode_output(prediction)
            self._infer_ms=(time.perf_counter()-started)*1000.0
            # A bounded, time-dependent filter prevents jitter while avoiding
            # long-lived stale values after a camera stop or backend switch.
            if self._previous is None or timestamp-self._previous_at>0.40:
                filtered=vector.copy()
            else:
                dt=max(0.001,min(timestamp-self._previous_at,0.1))
                cutoff=12.0
                a=(2*np.pi*cutoff*dt)/(1+2*np.pi*cutoff*dt)
                filtered=(self._previous*(1-a)+vector*a).astype(np.float32)
            self._previous=filtered
            self._previous_at=timestamp
            mapped={name:float(filtered[i]) for i,name in enumerate(BABBLE_205_NAMES)}
            raw={name:float(vector[i]) for i,name in enumerate(BABBLE_205_NAMES)}
            self._frames+=1
            return FaceFrame(timestamp=timestamp, available=True, detected=True,
                confidence=1.0, inference_ms=self._infer_ms, provider=self.name,
                message="Babble 2.0.5 · 45 canales",raw={
                    "provider_mode":"babble_v2.0.5", "unified_expressions":mapped,
                    "raw_unified_expressions":raw, "roi":actual_roi,
                    "reliability":1.0,"inference_ms":self._infer_ms,
                    "tongue_available":True, "channels":45,
                })
        except Exception as error:
            self._state=ProviderState.ERROR
            self._message=f"Error Babble: {error}"
            return FaceFrame(timestamp=timestamp,provider=self.name,message=self._message)
