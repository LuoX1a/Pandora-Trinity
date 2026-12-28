"""Encrypted model container used by Pandora release builds.

The Store/installer build keeps neural assets out of loose model files.
Models are packed into ``runtime/pandora_models.pak`` with AES-256-GCM and are
opened directly from memory by the relevant runtime (ONNX Runtime for XVERSE,
h5py/torch for GazeML). This is intended to prevent
casual browsing/copying of model files; it is not presented as DRM and cannot
make reverse engineering impossible on a user-controlled PC.

Development/source builds remain compatible with loose model files so the
tracking stack can be tested without running the release packer first.
"""
from __future__ import annotations

import io
import json
import struct
import threading
import zipfile
from functools import lru_cache
from pathlib import Path

MAGIC = b"PANDORA-MODELS-1\0"
AAD = b"PandorasWave::ModelBundle::v1"

# The production build script replaces this module with a random build-specific
# key before Nuitka compiles it.  A source checkout intentionally has no key.
try:
    from ._release_model_key import MODEL_BUNDLE_KEY_HEX
except Exception:  # pragma: no cover - source/dev fallback
    MODEL_BUNDLE_KEY_HEX = ""

_lock = threading.RLock()


def _project_root() -> Path:
    # pandora/core/secure_model_bundle.py -> project root
    return Path(__file__).resolve().parents[2]


def bundle_path() -> Path:
    return _project_root() / "runtime" / "pandora_models.pak"


def release_key() -> bytes | None:
    try:
        raw = bytes.fromhex(str(MODEL_BUNDLE_KEY_HEX).strip())
    except Exception:
        return None
    return raw if len(raw) == 32 else None


@lru_cache(maxsize=1)
def _open_bundle() -> tuple[dict, dict[str, bytes]] | None:
    path = bundle_path()
    key = release_key()
    if key is None or not path.is_file():
        return None
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        payload = path.read_bytes()
        if len(payload) < len(MAGIC) + 12 + 16 or not payload.startswith(MAGIC):
            return None
        offset = len(MAGIC)
        nonce = payload[offset:offset + 12]
        ciphertext = payload[offset + 12:]
        archive_bytes = AESGCM(key).decrypt(nonce, ciphertext, AAD)
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            models: dict[str, bytes] = {}
            for item in manifest.get("models", []):
                logical = str(item.get("logical_name", "")).strip()
                member = str(item.get("member", "")).strip()
                if logical and member:
                    models[logical] = archive.read(member)
        return manifest, models
    except Exception:
        return None


def clear_bundle_cache() -> None:
    with _lock:
        _open_bundle.cache_clear()


def bundled_model_bytes(logical_name: str) -> bytes | None:
    with _lock:
        opened = _open_bundle()
        if opened is None:
            return None
        _manifest, models = opened
        data = models.get(str(logical_name))
        return bytes(data) if data is not None else None


def bundled_model_manifest() -> dict:
    with _lock:
        opened = _open_bundle()
        if opened is None:
            return {}
        return dict(opened[0])



def release_bundle_expected() -> bool:
    """True only in compiled release builds with an embedded bundle key."""
    return release_key() is not None


def has_bundled_model(logical_name: str) -> bool:
    return bundled_model_bytes(logical_name) is not None
