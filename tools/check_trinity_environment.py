"""Fast verification before reusing a Windows Trinity development environment."""
from __future__ import annotations
import importlib.util
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    modules = ("PySide6", "cv2", "numpy", "cryptography", "onnxruntime")
    missing = [m for m in modules if importlib.util.find_spec(m) is None]
    if missing:
        print("Dependencias incompletas:", ", ".join(missing))
        return 1
    # The wheel name (not just import onnxruntime) distinguishes GPU from CPU.
    try:
        wheel_version = metadata.version("onnxruntime-gpu")
    except metadata.PackageNotFoundError:
        print("Falta distribucion onnxruntime-gpu")
        return 1
    if wheel_version != "1.23.2":
        print("Version GPU no validada:", wheel_version)
        return 1
    for conflicting in ("onnxruntime", "onnxruntime-directml"):
        try:
            print("Distribucion ORT incompatible presente:", conflicting, metadata.version(conflicting))
            return 1
        except metadata.PackageNotFoundError:
            pass
    import onnxruntime as ort
    sys.path.insert(0, str(ROOT))
    from pandora.trinity.gpu_runtime import configure_gpu_runtime
    configure_gpu_runtime()
    if hasattr(ort, "preload_dlls"):
        try:ort.preload_dlls()
        except Exception as e:print("CUDA/cuDNN preload:", str(e)[:220])
    if "CUDAExecutionProvider" not in ort.get_available_providers():
        print("CUDAExecutionProvider ausente:", ort.get_available_providers())
        return 1
    for model in ("babble_205.onnx", "ritnet_original_fp16.onnx"):
        if not (ROOT / "runtime" / "models" / model).is_file():
            print("Modelo ausente:", model)
            return 1
    print("GPU CUDA disponible en Python", sys.version.split()[0], "con ORT", wheel_version)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
