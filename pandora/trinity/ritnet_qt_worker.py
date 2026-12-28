"""Non-blocking, latest-frame-only RITNet inference worker.

The camera buffer is not mutated anywhere after receipt. Passing its reference
avoids an unnecessary full-frame copy on every UI/camera tick. Each result
carries the *exact* original frame and ID it was computed from.
"""
from __future__ import annotations
from collections import deque
import threading
import weakref
import time
import numpy as np
from PySide6.QtCore import QThread, Signal
from .ritnet_inference import RITNetONNXEngine
from .eye_temporal import EyeTemporalState
from .classic_roi import ClassicHistory,detect,settings
from .classic_auto import probe


_engine_lock = threading.Lock()
_shared_ref = None


def shared_engine():
    """Workers own the runtime. The last idle worker releases the CUDA session."""
    global _shared_ref
    with _engine_lock:
        engine = _shared_ref() if _shared_ref else None
        if engine is None:
            engine = RITNetONNXEngine()
            _shared_ref = weakref.ref(engine)
        return engine


class LatestEyeWorker(QThread):
    status_changed = Signal(bool, str)
    result_ready = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._condition = threading.Condition()
        self._running = True
        self._latest = None
        self.replaced = 0
        self._samples = deque(maxlen=90)
        self._result = None
        self._result_pending = False

    def take_latest_result(self):
        with self._condition:
            result = self._result
            self._result = None
            self._result_pending = False
            return result

    def _publish_result(self, result):
        with self._condition:
            self._result = result
            notify = not self._result_pending
            self._result_pending = True
        if notify:
            self.result_ready.emit(None)

    def submit(self, frame, observed_monotonic=None, frame_id=0, *, source_generation=0):
        if frame is None or not getattr(frame, "size", 0):
            return
        with self._condition:
            if not self._running:
                return
            if self._latest is not None:
                self.replaced += 1
            # Never modify the camera frame in the inference/preview path.
            self._latest = (frame, observed_monotonic, int(frame_id), source_generation)
            self._condition.notify()

    def stop(self, wait=True):
        with self._condition:
            self._running = False
            self._latest = None
            self._result = None
            self._condition.notify_all()
        if wait:
            # Native CUDA initialization cannot be interrupted safely. Explicit
            # shutdown must not destroy a still-running QThread after 2 s.
            self.wait()


class RITNetEyeWorker(LatestEyeWorker):
    classic_config=settings()
    setup_stage=None

    def run(self):
        inference_id = 0
        engine = None
        self.status_changed.emit(False,"RITNet en espera de vídeo")
        temporal = EyeTemporalState()
        history = ClassicHistory()
        last_generation = None
        while True:
            with self._condition:
                self._condition.wait_for(lambda: not self._running or self._latest is not None,
                                         timeout=8. if engine is not None else None)
                if not self._running:
                    break
                job,self._latest = self._latest,None
                skipped = self.replaced
            if job is None:
                engine = None
                history = ClassicHistory()
                temporal.reset()
                self._samples.clear()
                self.status_changed.emit(False,"RITNet en espera de vídeo")
                continue
            try:
                cold = engine is None
                if cold:
                    engine = shared_engine()
                    with self._condition:
                        if not self._running:
                            break
                        if self._latest is not None:
                            job,self._latest = self._latest,None
                frame, observed_monotonic, frame_id, source_generation = job
                config=self.classic_config
                stage=self.setup_stage
                result = engine.infer(frame)
                # The ONLY slice is inside detect, after full-frame inference.
                # A missing ROI or detector error must leave the lid stream alive.
                start=time.perf_counter()
                try:
                    candidate = detect(frame,config,frame_id,source_generation,observed_monotonic)
                    result["classic_pupil"] = history.update(candidate)
                except Exception as error:
                    history = ClassicHistory()
                    result["classic_pupil"]=None
                    result["classic_error"]=type(error).__name__
                result["classic_ms"]=(time.perf_counter()-start)*1000.
                if stage and result.get("classic_pupil"):
                    before=time.perf_counter()
                    try:
                        result["classic_probe"]=probe(frame,result["raw_mask"],candidate,stage)
                    except Exception as error:
                        result["classic_probe_error"]=type(error).__name__
                    result["classic_probe_ms"]=(time.perf_counter()-before)*1000.
                inference_id += 1
                if cold:
                    self.status_changed.emit(True,"RITNet FP16 · CUDA listo")
                now = time.perf_counter()
                if source_generation != last_generation:
                    temporal.reset()
                    self._samples.clear()
                    last_generation = source_generation
                observed = observed_monotonic if observed_monotonic is not None else now
                if not temporal.update(result, frame_id, observed):
                    continue
                self._samples.append(now)
                while self._samples and now - self._samples[0] > 2.0:
                    self._samples.popleft()
                fps = ((len(self._samples) - 1) / (self._samples[-1] - self._samples[0])
                       if len(self._samples) >= 2 else 0.0)
                result.update({
                    'frame_id': frame_id,
                    'inference_id': inference_id,
                    'source_generation': source_generation,
                    'source_frame': frame,
                    'observed_monotonic': observed_monotonic,
                    'result_monotonic': now,
                    'effective_fps': fps,
                    'replaced_frames': skipped,
                    'pipeline_ms': max(0.0, (now - observed_monotonic) * 1000.0)
                        if observed_monotonic is not None else 0.0,
                })
            except Exception as exc:
                self.status_changed.emit(False, f'RITNet fallo de inferencia: {exc}')
                break
            self._publish_result(result)
            job = frame = result = None

