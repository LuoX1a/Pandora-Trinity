"""Pandora Expression Protocol (PEP) v1.

PEP exposes Pandora's *canonical* face state without coupling external tools to
IVY cameras, XVERSE VRFaceTracking, the Blink Engine, Live2D or VRChat.  The protocol
is intentionally small: stable channel names, documented ranges, an OSC path
for each channel and a machine-readable manifest.

The first public profile mirrors the expressions Pandora can currently produce
from IVY eyes plus the pinned XVERSE VRFaceTracking mouth engine. Future input
providers can feed the same canonical state without changing PEP consumers.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
import re
import time
from typing import Any, Iterable

PEP_NAME = "Pandora Expression Protocol"
PEP_VERSION = "1.0"
PEP_OSC_ROOT = "/pandora/v1"


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    category: str
    osc_address: str
    minimum: float = 0.0
    maximum: float = 1.0
    neutral: float = 0.0
    description: str = ""
    eye_key: str = ""
    unified_key: str = ""
    mouth_key: str = ""


_EYES: tuple[ChannelSpec, ...] = (
    ChannelSpec("EyeLeftX", "eyes", f"{PEP_OSC_ROOT}/eye/left/x", -1.0, 1.0, 0.0, "Horizontal gaze of the left eye.", eye_key="left_x"),
    ChannelSpec("EyeLeftY", "eyes", f"{PEP_OSC_ROOT}/eye/left/y", -1.0, 1.0, 0.0, "Vertical gaze of the left eye.", eye_key="left_y"),
    ChannelSpec("EyeRightX", "eyes", f"{PEP_OSC_ROOT}/eye/right/x", -1.0, 1.0, 0.0, "Horizontal gaze of the right eye.", eye_key="right_x"),
    ChannelSpec("EyeRightY", "eyes", f"{PEP_OSC_ROOT}/eye/right/y", -1.0, 1.0, 0.0, "Vertical gaze of the right eye.", eye_key="right_y"),
    ChannelSpec("EyeClosedLeft", "eyelids", f"{PEP_OSC_ROOT}/eye/left/closed", 0.0, 1.0, 0.0, "Canonical left eyelid closure: 0=open, 1=closed.", eye_key="left_closure"),
    ChannelSpec("EyeClosedRight", "eyelids", f"{PEP_OSC_ROOT}/eye/right/closed", 0.0, 1.0, 0.0, "Canonical right eyelid closure: 0=open, 1=closed.", eye_key="right_closure"),
    ChannelSpec("EyeSquintLeft", "eyelids", f"{PEP_OSC_ROOT}/eye/left/squint", 0.0, 1.0, 0.0, "Left eye squint amount.", eye_key="left_squint"),
    ChannelSpec("EyeSquintRight", "eyelids", f"{PEP_OSC_ROOT}/eye/right/squint", 0.0, 1.0, 0.0, "Right eye squint amount.", eye_key="right_squint"),
    ChannelSpec("EyeWideLeft", "eyelids", f"{PEP_OSC_ROOT}/eye/left/wide", 0.0, 1.0, 0.0, "Left eye wide/open emphasis.", eye_key="left_wide"),
    ChannelSpec("EyeWideRight", "eyelids", f"{PEP_OSC_ROOT}/eye/right/wide", 0.0, 1.0, 0.0, "Right eye wide/open emphasis.", eye_key="right_wide"),
)

# XVERSE VRFaceTracking exposes 32 neural output coefficients. The first
# coefficient is a shared cheek-puff value, so Pandora exposes it as both
# CheekPuffLeft and CheekPuffRight for the canonical ARKit/VRCFT-style state.
# The current public XVERSE model therefore maps to 33 named face channels.
_MOUTH_NAMES: tuple[str, ...] = (
    "CheekPuffLeft", "CheekPuffRight", "CheekSuckLeft", "CheekSuckRight",
    "JawOpen", "JawForward", "JawLeft", "JawRight", "NoseSneerLeft", "NoseSneerRight",
    "MouthFunnel", "MouthPucker", "MouthLeft", "MouthRight", "MouthRollUpper", "MouthRollLower",
    "MouthShrugUpper", "MouthShrugLower", "MouthClose", "MouthSmileLeft", "MouthSmileRight",
    "MouthFrownLeft", "MouthFrownRight", "MouthDimpleLeft", "MouthDimpleRight",
    "MouthUpperUpLeft", "MouthUpperUpRight", "MouthLowerDownLeft", "MouthLowerDownRight",
    "MouthPressLeft", "MouthPressRight", "MouthStretchLeft", "MouthStretchRight",
)

_MOUTH_FALLBACK_KEYS: dict[str, str] = {
    "CheekPuffLeft": "cheek_puff_left",
    "CheekPuffRight": "cheek_puff_right",
    "CheekSuckLeft": "cheek_suck_left",
    "CheekSuckRight": "cheek_suck_right",
    "JawOpen": "jaw_open",
    "JawForward": "jaw_forward",
    "JawLeft": "jaw_left",
    "JawRight": "jaw_right",
    "NoseSneerLeft": "nose_sneer_left",
    "NoseSneerRight": "nose_sneer_right",
    "MouthFunnel": "funnel",
    "MouthPucker": "pucker",
    "MouthLeft": "mouth_left",
    "MouthRight": "mouth_right",
    "MouthRollUpper": "mouth_roll_upper",
    "MouthRollLower": "mouth_roll_lower",
    "MouthShrugUpper": "mouth_shrug_upper",
    "MouthShrugLower": "mouth_shrug_lower",
    "MouthClose": "mouth_closed",
    "MouthSmileLeft": "smile_left",
    "MouthSmileRight": "smile_right",
    "MouthFrownLeft": "frown_left",
    "MouthFrownRight": "frown_right",
    "MouthDimpleLeft": "mouth_dimple_left",
    "MouthDimpleRight": "mouth_dimple_right",
    "MouthUpperUpLeft": "mouth_upper_up_left",
    "MouthUpperUpRight": "mouth_upper_up_right",
    "MouthLowerDownLeft": "mouth_lower_down_left",
    "MouthLowerDownRight": "mouth_lower_down_right",
    "MouthPressLeft": "mouth_press_left",
    "MouthPressRight": "mouth_press_right",
    "MouthStretchLeft": "mouth_stretch_left",
    "MouthStretchRight": "mouth_stretch_right",
}


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _category_for(name: str) -> str:
    if name.startswith("Cheek"):
        return "cheeks"
    if name.startswith("Jaw"):
        return "jaw"
    if name.startswith("Nose"):
        return "nose"
    return "mouth"


_MOUTH: tuple[ChannelSpec, ...] = tuple(
    ChannelSpec(
        name=name,
        category=_category_for(name),
        osc_address=f"{PEP_OSC_ROOT}/face/{_snake(name)}",
        minimum=0.0,
        maximum=1.0,
        neutral=0.0,
        description=f"Canonical facial expression channel: {name}.",
        unified_key=name,
        mouth_key=_MOUTH_FALLBACK_KEYS.get(name, ""),
    )
    for name in _MOUTH_NAMES
)

CHANNEL_SPECS: tuple[ChannelSpec, ...] = _EYES + _MOUTH
CHANNEL_BY_NAME: dict[str, ChannelSpec] = {spec.name: spec for spec in CHANNEL_SPECS}


def _finite(value: Any, default: float = 0.0) -> float:
    try:
        numeric = float(value)
    except Exception:
        return float(default)
    return numeric if math.isfinite(numeric) else float(default)


def _clamp(value: Any, low: float, high: float) -> float:
    return max(float(low), min(float(high), _finite(value)))


def _mouth_value(spec: ChannelSpec, mouth: dict[str, Any], unified: dict[str, Any]) -> tuple[float, bool]:
    if spec.unified_key and spec.unified_key in unified:
        return _clamp(unified.get(spec.unified_key), spec.minimum, spec.maximum), True
    if spec.mouth_key and spec.mouth_key in mouth:
        return _clamp(mouth.get(spec.mouth_key), spec.minimum, spec.maximum), True
    # Useful symmetric fallbacks for the compact Pandora state.
    if spec.name == "CheekPuffLeft" and "cheek_puff" in mouth:
        return _clamp(mouth.get("cheek_puff"), 0.0, 1.0), True
    if spec.name == "CheekPuffRight" and "cheek_puff" in mouth:
        return _clamp(mouth.get("cheek_puff"), 0.0, 1.0), True
    if spec.name == "CheekSuckLeft" and "cheek_suck" in mouth:
        return _clamp(mouth.get("cheek_suck"), 0.0, 1.0), True
    if spec.name == "CheekSuckRight" and "cheek_suck" in mouth:
        return _clamp(mouth.get("cheek_suck"), 0.0, 1.0), True
    return spec.neutral, False


def build_expression_snapshot(
    eye: dict[str, Any] | None,
    mouth: dict[str, Any] | None,
    blink_channels: dict[str, Any] | None = None,
    *,
    left_confidence: float = 0.0,
    right_confidence: float = 0.0,
    output_hz: float = 0.0,
    pandora_version: str = "",
) -> dict[str, Any]:
    """Build one self-describing PEP frame from Pandora's canonical state."""
    eye = dict(eye or {})
    mouth = dict(mouth or {})
    blink_channels = dict(blink_channels or {})
    unified = dict(mouth.get("unified_expressions", {}) or {})
    raw_unified = dict(mouth.get("raw_unified_expressions", {}) or {})
    mouth_confidence = _clamp(mouth.get("confidence", 0.0), 0.0, 1.0)
    mouth_source = str(mouth.get("provider_mode", "") or "Pandora Face Engine")

    channels: dict[str, dict[str, Any]] = {}
    for spec in CHANNEL_SPECS:
        available = False
        raw = filtered = final = spec.neutral
        confidence = 0.0
        source = "Unavailable"

        if spec.eye_key:
            final = _clamp(eye.get(spec.eye_key, spec.neutral), spec.minimum, spec.maximum)
            available = spec.eye_key in eye
            side = "left" if "Left" in spec.name else "right"
            confidence = _clamp(left_confidence if side == "left" else right_confidence, 0.0, 1.0)
            if spec.name.startswith("EyeClosed"):
                blink = dict(blink_channels.get(side, {}) or {})
                raw = _clamp(blink.get("raw", final), spec.minimum, spec.maximum)
                filtered = _clamp(blink.get("interpreted", final), spec.minimum, spec.maximum)
                source = "Pandora Blink Engine"
                available = available or bool(blink)
            else:
                raw = final
                filtered = final
                source = "Pandora Eye Fusion"
        else:
            final, available = _mouth_value(spec, mouth, unified)
            if spec.unified_key and spec.unified_key in raw_unified:
                raw = _clamp(raw_unified.get(spec.unified_key), spec.minimum, spec.maximum)
            else:
                raw = final
            # unified_expressions are the calibrated/filtered provider values;
            # Pandora's canonical fallback is already post-provider processing.
            filtered = final
            confidence = mouth_confidence if available else 0.0
            source = mouth_source if available else "Unavailable"

        channels[spec.name] = {
            "value": float(final),
            "raw": float(raw),
            "filtered": float(filtered),
            "confidence": float(confidence),
            "available": bool(available),
            "source": source,
            "category": spec.category,
            "minimum": spec.minimum,
            "maximum": spec.maximum,
            "neutral": spec.neutral,
            "osc_address": spec.osc_address,
        }

    now = time.time()
    return {
        "protocol": PEP_NAME,
        "protocol_version": PEP_VERSION,
        "pandora_version": str(pandora_version or ""),
        "timestamp_unix": now,
        "timestamp_iso": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="milliseconds"),
        "eye_active": bool(eye.get("active", False)),
        "face_active": bool(mouth.get("active", False)),
        "output_hz": _finite(output_hz),
        "provider": {
            "eyes": "Pandora Eye Fusion",
            "eyelids": "Pandora Blink Engine",
            "face": mouth_source,
        },
        "channels": channels,
    }


def build_manifest(pandora_version: str = "") -> dict[str, Any]:
    """Return the portable PEP v1 channel reference used by Export Manifest."""
    channels = []
    for spec in CHANNEL_SPECS:
        item = asdict(spec)
        item.pop("eye_key", None)
        item.pop("unified_key", None)
        item.pop("mouth_key", None)
        channels.append(item)
    return {
        "protocol": PEP_NAME,
        "protocol_version": PEP_VERSION,
        "osc_root": PEP_OSC_ROOT,
        "pandora_version": str(pandora_version or ""),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "coordinate_convention": {
            "eyes": "X/Y are normalized signed axes in [-1, +1].",
            "eyelid_closure": "0=open, 1=closed.",
            "expressions": "Unless otherwise stated, 0=neutral and 1=maximum expression.",
        },
        "status_addresses": {
            "eye_active": f"{PEP_OSC_ROOT}/status/eye_active",
            "face_active": f"{PEP_OSC_ROOT}/status/face_active",
            "frame": f"{PEP_OSC_ROOT}/status/frame",
        },
        "notes": [
            "PEP exports Pandora's final canonical state; consumers do not need IVY hardware.",
            "RAW/FILTERED diagnostic values are available in JSONL captures and Expression Studio.",
            "Unavailable provider-specific shapes remain neutral and are marked available=false in diagnostic snapshots.",
            "The current face profile maps XVERSE VRFaceTracking's 32 neural coefficients to 33 named ARKit/VRCFT-style channels; PEP itself remains provider-agnostic.",
        ],
        "channels": channels,
    }


def ordered_channel_names() -> tuple[str, ...]:
    return tuple(spec.name for spec in CHANNEL_SPECS)
