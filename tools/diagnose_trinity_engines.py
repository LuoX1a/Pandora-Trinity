#!/usr/bin/env python3
"""Quick Windows runtime diagnosis for Pandora Trinity (no hardware needed)."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    print("Pandora Trinity — comprobación de motores")
    print("Python:", sys.executable)
    print("Modelos disponibles:")
    for name in ("babble_205.onnx", "ritnet_original_fp16.onnx"):
        path = ROOT / "runtime/models" / name
        print(" ", name, "OK" if path.is_file() else "NO ENCONTRADO", f"({path.stat().st_size} B)" if path.is_file() else "")
    try:
        import onnxruntime as ort
    except Exception as exc:
        print("ONNX Runtime: NO DISPONIBLE:", repr(exc))
        return 2
    print("ONNX Runtime:", ort.__version__)
    print("Providers:", ", ".join(ort.get_available_providers()))
    print("Para RITNet se necesita CUDAExecutionProvider; CPUExecutionProvider solo NO sirve con FP16.")
    import numpy as np
    try:
        from pandora.tracking.providers.babble_205_provider import Babble205MouthProvider
        babble = Babble205MouthProvider(ROOT)
        report = babble.diagnostics()
        if not report.available:
            raise RuntimeError(report.message)
        # A real model run, not just import success. No camera needed.
        frame = babble.process_frame(np.zeros((480, 640), dtype=np.uint8), (0, 0, 640, 480))
        if not frame.available or len(frame.raw.get("unified_expressions", {})) != 45:
            raise RuntimeError(frame.message)
        print("Babble: OK, 45 canales |", report.details.get("providers", ()),
              "| prueba", f"{frame.inference_ms:.1f} ms")
    except Exception as exc:
        print("Babble: ERROR", repr(exc))
        return 3
    try:
        from pandora.trinity.ritnet_inference import RITNetONNXEngine
        engine = RITNetONNXEngine(ROOT / "runtime/models/ritnet_original_fp16.onnx")
        test = engine.infer(np.zeros((480, 640), dtype=np.uint8))
        if test.get("mask") is None or test["mask"].shape != (480, 640):
            raise RuntimeError("RITNet no devolvio mascara 640x480")
        print("RITNet: CUDA OK |", engine.providers, "| input", engine.input_type,
              "| prueba", f"{test['inference_ms']:.1f} ms")
        import cv2
        from pandora.trinity.classic_roi import detect, settings
        image=np.full((480,640,3),160,np.uint8)
        cv2.ellipse(image,(320,240),(26,20),15,0,360,(12,12,12),-1)
        pupil=detect(image,settings((190,140,260,200)),1,1,0.)
        if not pupil["valid"] or np.linalg.norm(np.subtract(pupil["center"],(320,240)))>2:
            print("Classic: fallo de comprobación de pupila")
            return 4
        print("Classic: pupila de prueba correcta")
        return 0
    except Exception as exc:
        print("RITNet: ERROR", repr(exc))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
