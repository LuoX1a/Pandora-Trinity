"""Original RITNet FP16 ONNX integration for Pandora Trinity.

RITNet Lite's narrower networks were UNTRAINED and must not be used. This
module exports raw pupil/iris/eyelid evidence for Astra's 3-D calibrator.
The values are explicitly *not* calibrated gaze or blink probabilities.
"""
from __future__ import annotations

from pathlib import Path
import time
import threading
from contextlib import nullcontext
import cv2
import numpy as np

INPUT_HEIGHT = 640
INPUT_WIDTH = 400
INPUT_CONTRACT = "ritnet-full-preserve-g08-clahe15-v1"
SEGMENT_COLORS = np.array([[0,0,0], [220,150,55], [50,185,80], [155,80,235]], dtype=np.uint8)
SEGMENT_CLASSES = ("Fondo", "Esclerótica", "Iris", "Pupila")


# Pandora RITNet Lab v0.2 (`engine.py`) reference parameters, November 2026.
# The RITNet training input is (height=640, width=400) and normalized to [-1,+1].
# Lab applies its gamma and CLAHE after placement on the network canvas.
_GAMMA_LUT = np.clip(255 * (np.linspace(0, 1, 256) ** 0.8), 0, 255).astype(np.uint8)
_NORMALIZED = np.arange(256, dtype=np.float32) / 127.5 - 1.0
# OpenCV can look up uint16 on older builds too. The table stores the exact
# binary16 bit pattern from the original float32 normalization and cast.
_FP16_BITS = _NORMALIZED.astype(np.float16).view(np.uint16)


def prepare_eye(frame, roi=None, *, aspect="preserve", gamma=0.8, clahe_clip=1.5,
                output_dtype=np.float32):
    """Match Pandora_RITNet_Lab/engine.py, without requiring PyTorch in production.

    `aspect='stretch'` is the lab's DEFAULT, not a UI scaling choice.
    Production explicitly selects `aspect='preserve'`. In both
    cases the 8-element mapping keeps masks aligned with the input camera ROI.
    """
    if frame is None or frame.size == 0:
        raise ValueError("Fotograma ocular vacío")
    height, width = frame.shape[:2]
    x, y, rw, rh = map(int, roi if roi is not None else (0, 0, width, height))
    x = max(0, min(x, width - 1)); y = max(0, min(y, height - 1))
    rw = max(1, min(rw, width - x)); rh = max(1, min(rh, height - y))
    if rw < 24 or rh < 24:
        raise ValueError("ROI ocular demasiado pequeño")
    crop = frame[y:y+rh, x:x+rw]
    if crop.ndim == 2:
        gray = crop
    elif crop.shape[2] == 4:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGRA2GRAY)
    else:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    if aspect == "preserve":
        scale = min(INPUT_WIDTH/rw, INPUT_HEIGHT/rh)
        nw = max(1, min(INPUT_WIDTH, round(rw * scale)))
        nh = max(1, min(INPUT_HEIGHT, round(rh * scale)))
        ox = (INPUT_WIDTH - nw) // 2
        oy = (INPUT_HEIGHT - nh) // 2
        canvas = np.zeros((INPUT_HEIGHT, INPUT_WIDTH), dtype=np.uint8)
        canvas[oy:oy+nh, ox:ox+nw] = cv2.resize(
            gray, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        )
    elif aspect == "stretch":
        ox = oy = 0
        nw, nh = INPUT_WIDTH, INPUT_HEIGHT
        canvas = cv2.resize(gray, (INPUT_WIDTH, INPUT_HEIGHT),
                            interpolation=cv2.INTER_AREA if rw > INPUT_WIDTH else cv2.INTER_LINEAR)
    else:
        raise ValueError(f"Ajuste ocular desconocido: {aspect}")
    if not 0.1 <= float(gamma) <= 3.0 or not 0.1 <= float(clahe_clip) <= 10.0:
        raise ValueError("Gamma/CLAHE fuera de rango")
    lut = _GAMMA_LUT if float(gamma) == 0.8 else np.clip(
        255 * (np.linspace(0, 1, 256) ** float(gamma)), 0, 255).astype(np.uint8)
    corrected = cv2.LUT(canvas, lut)
    corrected = cv2.createCLAHE(clipLimit=float(clahe_clip), tileGridSize=(8, 8)).apply(corrected)
    if output_dtype == np.float16:
        normalized = cv2.LUT(corrected, _FP16_BITS).view(np.float16)
    else:
        normalized = cv2.LUT(corrected, _NORMALIZED)
    return normalized[None, None], (x, y, rw, rh, ox, oy, nw, nh)


def decode_eye_mask(logits,mapping):
    arr=np.asarray(logits)
    x,y,rw,rh,ox,oy,nw,nh=mapping
    visible = np.s_[oy:oy+nh,ox:ox+nw]
    if arr.ndim==4 and arr.shape[0]==1 and arr.shape[1]==4:
        # Discard only letterbox padding, after inference. Compare contiguous
        # class planes, retaining the first class on ties just like argmax.
        planes = arr[0, :, visible[0], visible[1]].astype(np.float32, copy=False)
        if np.isnan(planes).any():
            mask = planes.argmax(axis=0).astype(np.uint8)
        else:
            best = planes[0].copy()
            mask = np.zeros(best.shape, np.uint8)
            for label, plane in enumerate(planes[1:], 1):
                np.copyto(mask, label, where=plane > best)
                np.maximum(best, plane, out=best)
    elif arr.ndim==3 and arr.shape[0]==1:
        mask=arr[0][visible].astype(np.uint8)
    elif arr.ndim==2:
        mask=arr[visible].astype(np.uint8)
    else:
        raise ValueError(f"Forma inesperada de salida RITNet: {arr.shape}")
    if mask.shape!=(rh,rw):
        mask=cv2.resize(mask,(rw,rh),interpolation=cv2.INTER_NEAREST)
    if mask.max(initial=0)>3:
        raise ValueError("Clases de segmentación fuera de 0..3")
    return mask


def suppress_mask_speckles(mask, area_ratio=0.00007):
    """Remove tiny detached class islands, preserving major eye structures.

    This is *not* a substitute for pupil confidence or calibration. Components
    smaller than 0.007% of the ROI (at least 8 px) are a common source of
    single-pixel 'floating' overlays after inverse resizing. All other labels
    and the original class IDs remain unchanged. Processing stays in OpenCV.
    """
    if mask.ndim != 2 or mask.dtype != np.uint8:
        raise ValueError("Se esperaba una máscara 2D uint8")
    min_area = max(8, int(round(mask.size * float(area_ratio))))
    result = mask.copy()
    for class_id in (1, 2, 3):
        binary = cv2.compare(mask, class_id, cv2.CMP_EQ)
        x,y,w,h = cv2.boundingRect(binary)
        if not w:
            continue
        # All pixels of this label are inside the bounds, including every
        # disconnected fragment. Keep the area cutoff tied to the full frame.
        part = np.s_[y:y+h, x:x+w]
        count, labels, stats, _ = cv2.connectedComponentsWithStats(binary[part], connectivity=8)
        small = np.flatnonzero(stats[1:, cv2.CC_STAT_AREA] < min_area) + 1
        if not len(small):
            continue
        region = result[part]
        if len(small) > 32:
            discard = np.zeros(count, dtype=bool)
            discard[small] = True
            region[discard[labels]] = 0
            continue
        for index in small:
            left, top, width, height = stats[index, :4]
            box = np.s_[top:top+height, left:left+width]
            region[box][labels[box] == index] = 0
    return result


def mask_measurements(mask,roi,frame_shape):
    from .eye_quality import evaluate_eye_mask
    x,y,rw,rh=roi[:4]
    areas = class_areas(mask)
    pupil_area = areas[3]
    iris_area = areas[2] + pupil_area
    visible_area = mask.size - areas[0]
    quality = evaluate_eye_mask(mask)
    valid = quality['valid']
    center = quality.pop('pupil_center_roi')
    candidate = quality.pop('pupil_candidate_roi')
    cx, cy = center if center is not None else (None, None)
    # Aperture is ONLY a raw segmentation fraction; Astra must learn user-specific
    # open/squint/closed references and distinguish occlusion from failed tracking.
    openness=visible_area/max(1.0,float(rw*rh))
    pupil_norm=(cx/max(1,rw),1.0-cy/max(1,rh)) if valid else None
    pupil_frame=(cx+x,cy+y) if valid else None
    candidate_frame = (candidate[0]+x, candidate[1]+y) if candidate is not None else None
    return {**quality,"valid":bool(valid),"pupil_norm":pupil_norm,"pupil_frame":pupil_frame,
            "pupil_candidate_frame": candidate_frame,
            "pupil_area":pupil_area,"iris_area":iris_area,"visible_area":visible_area, "class_areas": areas,
            "raw_aperture_fraction":float(openness),"blink_state":"uncalibrated",
            "frame_width":int(frame_shape[1]),"frame_height":int(frame_shape[0])}


def class_areas(mask):
    """Count the four categorical values in source-frame pixels."""
    return tuple(map(int, cv2.calcHist([mask], [0], None, [4], [0, 4]).ravel()))


class RITNetONNXEngine:
    """Share only CUDA execution. Frames and the two postprocessors remain local."""
    def __init__(self,model_path=None,profile_prefix=None):
        self.model_path=Path(model_path or Path(__file__).resolve().parents[2]/'runtime/models/ritnet_original_fp16.onnx')
        self.session=None
        self.providers=()
        self.input_name=None
        self.output_name=None
        self.input_type=None
        self.profile_prefix=profile_prefix
        self._run_lock=threading.Lock()
        self.initialize()

    def initialize(self):
        from .gpu_runtime import configure_gpu_runtime
        configure_gpu_runtime()
        import onnxruntime as ort
        # On Windows, recent ORT builds can preload CUDA/cuDNN from the
        # installed GPU runtime (or from PyTorch) before session creation.
        preload = getattr(ort, "preload_dlls", None)
        if callable(preload):
            try:
                preload(directory="")
            except Exception:
                pass  # keep the exact ORT provider error below
        if not self.model_path.is_file():
            raise FileNotFoundError(f"Modelo RITNet ausente: {self.model_path}")
        providers=ort.get_available_providers()
        if 'CUDAExecutionProvider' not in providers:
            # FP16 export is CUDA-oriented. Fail clearly rather than pretend a
            # CPU fallback passed real-time speed / correctness criteria.
            raise RuntimeError(
                'CUDAExecutionProvider ausente. ONNX providers=' + repr(providers)
                + '. En este entorno instala onnxruntime-gpu (no onnxruntime CPU) '
                + 'y verifica CUDA/cuDNN compatibles.')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=1
        if self.profile_prefix:
            opts.enable_profiling=True
            opts.profile_file_prefix=str(self.profile_prefix)
        opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session=ort.InferenceSession(str(self.model_path),sess_options=opts,
                                          providers=[('CUDAExecutionProvider', {'cudnn_conv_algo_search':'HEURISTIC'}),'CPUExecutionProvider'])
        # ORT otherwise retries EP_FAIL on CPU and leaves our cached CUDA
        # label looking successful. Shape-only CPU nodes remain permitted.
        self.session.disable_fallback()
        self.providers=tuple(self.session.get_providers())
        if not self.providers or self.providers[0]!='CUDAExecutionProvider':
            raise RuntimeError('ONNX Runtime no activó CUDA para RITNet')
        input_info=self.session.get_inputs()[0]
        self.input_name=input_info.name
        self.input_type=input_info.type
        if tuple(input_info.shape[1:]) != (1,INPUT_HEIGHT,INPUT_WIDTH):
            raise RuntimeError(f"Dimensiones de entrada RITNet inesperadas: {input_info.shape}")
        if self.input_type not in ("tensor(float16)", "tensor(float)"):
            raise RuntimeError(f"RITNet input no compatible: {self.input_type}")
        self.output_name=self.session.get_outputs()[0].name

    def infer(self,frame):
        start=time.perf_counter()
        dtype = np.float16 if self.input_type=="tensor(float16)" else np.float32
        tensor,mapping=prepare_eye(frame,aspect="preserve",output_dtype=dtype)
        pre_done=time.perf_counter()
        with getattr(self,"_run_lock",None) or nullcontext():
            onnx_start=time.perf_counter()
            output=self.session.run([self.output_name],{self.input_name:tensor})[0]
        onnx_done=time.perf_counter()
        raw_mask=decode_eye_mask(output,mapping)
        mask=suppress_mask_speckles(raw_mask)
        measures=mask_measurements(mask,mapping,frame.shape)
        from .ocular_features import raw_eye_features
        measures["ocular_geometry"] = raw_eye_features(raw_mask, measures)
        measures["input_contract"] = INPUT_CONTRACT
        measures["input_mapping"] = mapping
        measures["raw_class_areas"] = class_areas(raw_mask)
        measures["raw_aperture_fraction"] = 1.0 - measures["raw_class_areas"][0] / raw_mask.size
        post_done=time.perf_counter()
        measures.update({"mask":mask,"raw_mask":raw_mask,"roi":mapping[:4],"inference_ms":(post_done-start)*1000,
                         "preprocess_ms":(pre_done-start)*1000,
                         "queue_ms":(onnx_start-pre_done)*1000,
                         "onnx_ms":(onnx_done-onnx_start)*1000,
                         "postprocess_ms":(post_done-onnx_done)*1000,
                         "sample_time":time.time(),"engine":"RITNet-original-FP16",
                         "providers":self.providers})
        return measures
