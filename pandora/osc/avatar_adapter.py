"""Automatic VRChat/VRCFaceTracking avatar parameter adapter.

Pandora keeps one canonical tracking state and translates it to the parameter
surface exposed by the current avatar.  The adapter intentionally separates:

* exact VRCFT v5 / Unified Expressions v2 routes (including arbitrary prefixes),
* simplified v2 routes,
* legacy / ARKit-style aliases,
* Binary Bool groups (``Parameter1/2/4/8`` plus optional ``Negative``), and
* split positive-only axes such as ARKit EyeLookIn/EyeLookOut.

The module only describes routes.  It does not perform network I/O and can be
validated independently of VRChat and Qt.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Iterable


@dataclass(frozen=True)
class ParameterRecord:
    name: str
    address: str
    value_type: str = "Float"
    value: Any = None


@dataclass(frozen=True)
class RouteSpec:
    source_key: str
    transform: str = "identity"
    category: str = "face"
    fidelity: str = "base"


class AvatarParameterAdapter:
    """Discover the most faithful automatic OSC routes for one avatar."""

    # Exact VRCFT v5 names.  The key is the leaf after the last ``/v2/``.
    # These names and ranges follow the current VRCFaceTracking parameter docs.
    V2_ROUTE_CATALOG: dict[str, RouteSpec] = {
        # Tracking state
        "EyeTrackingActive": RouteSpec("active", category="status"),
        "ExpressionTrackingActive": RouteSpec("expression_active", category="status"),
        "LipTrackingActive": RouteSpec("lip_active", category="status"),

        # Eyes: base and simplified
        "EyeLeftX": RouteSpec("left_x", category="eyes"),
        "EyeLeftY": RouteSpec("left_y", category="eyes"),
        "EyeRightX": RouteSpec("right_x", category="eyes"),
        "EyeRightY": RouteSpec("right_y", category="eyes"),
        "EyeX": RouteSpec("combined_x", category="eyes", fidelity="simplified"),
        "EyeY": RouteSpec("combined_y", category="eyes", fidelity="simplified"),
        "EyeLidLeft": RouteSpec("left_closure", "eyelid_openness", "eyes"),
        "EyeLidRight": RouteSpec("right_closure", "eyelid_openness", "eyes"),
        "EyeLid": RouteSpec("combined_closure", "eyelid_openness", "eyes", "simplified"),
        "EyeSquintLeft": RouteSpec("left_squint", category="eyes"),
        "EyeSquintRight": RouteSpec("right_squint", category="eyes"),
        "EyeSquint": RouteSpec("combined_squint", category="eyes", fidelity="simplified"),
        "PupilDilation": RouteSpec("pupil_dilation", category="eyes", fidelity="simplified"),
        "PupilDiameterLeft": RouteSpec("pupil_diameter_left", category="eyes"),
        "PupilDiameterRight": RouteSpec("pupil_diameter_right", category="eyes"),
        "PupilDiameter": RouteSpec("pupil_diameter", category="eyes", fidelity="simplified"),

        # Brows (available when a face provider exposes them)
        "BrowPinchLeft": RouteSpec("brow_pinch_left", category="brows"),
        "BrowPinchRight": RouteSpec("brow_pinch_right", category="brows"),
        "BrowLowererLeft": RouteSpec("brow_lowerer_left", category="brows"),
        "BrowLowererRight": RouteSpec("brow_lowerer_right", category="brows"),
        "BrowInnerUpLeft": RouteSpec("brow_inner_up_left", category="brows"),
        "BrowInnerUpRight": RouteSpec("brow_inner_up_right", category="brows"),
        "BrowOuterUpLeft": RouteSpec("brow_outer_up_left", category="brows"),
        "BrowOuterUpRight": RouteSpec("brow_outer_up_right", category="brows"),
        "BrowDownLeft": RouteSpec("brow_down_left", category="brows", fidelity="simplified"),
        "BrowDownRight": RouteSpec("brow_down_right", category="brows", fidelity="simplified"),
        "BrowOuterUp": RouteSpec("brow_outer_up", category="brows", fidelity="simplified"),
        "BrowInnerUp": RouteSpec("brow_inner_up", category="brows", fidelity="simplified"),
        "BrowUp": RouteSpec("brow_up", category="brows", fidelity="simplified"),
        "BrowExpressionLeft": RouteSpec("brow_expression_left", category="brows", fidelity="simplified"),
        "BrowExpressionRight": RouteSpec("brow_expression_right", category="brows", fidelity="simplified"),
        "BrowExpression": RouteSpec("brow_expression", category="brows", fidelity="simplified"),

        # Nose and cheeks
        "NoseSneerLeft": RouteSpec("nose_sneer_left", category="face"),
        "NoseSneerRight": RouteSpec("nose_sneer_right", category="face"),
        "NoseSneer": RouteSpec("nose_sneer", category="face", fidelity="simplified"),
        "NasalDilationLeft": RouteSpec("nasal_dilation_left", category="face"),
        "NasalDilationRight": RouteSpec("nasal_dilation_right", category="face"),
        "NasalConstrictLeft": RouteSpec("nasal_constrict_left", category="face"),
        "NasalConstrictRight": RouteSpec("nasal_constrict_right", category="face"),
        "CheekSquintLeft": RouteSpec("cheek_squint_left", category="face"),
        "CheekSquintRight": RouteSpec("cheek_squint_right", category="face"),
        "CheekSquint": RouteSpec("cheek_squint", category="face", fidelity="simplified"),
        "CheekPuffSuckLeft": RouteSpec("cheek_puff_suck_left", category="face"),
        "CheekPuffSuckRight": RouteSpec("cheek_puff_suck_right", category="face"),
        "CheekPuffSuck": RouteSpec("cheek_puff_suck", category="face", fidelity="simplified"),

        # Jaw
        "JawOpen": RouteSpec("jaw_open", category="mouth"),
        "MouthClosed": RouteSpec("mouth_closed", category="mouth"),
        "JawX": RouteSpec("jaw_x", category="mouth"),
        "JawZ": RouteSpec("jaw_z", category="mouth"),
        "JawClench": RouteSpec("jaw_clench", category="mouth"),
        "JawMandibleRaise": RouteSpec("jaw_mandible_raise", category="mouth"),

        # Lip base shapes
        "LipSuckUpperLeft": RouteSpec("lip_suck_upper", category="mouth"),
        "LipSuckUpperRight": RouteSpec("lip_suck_upper", category="mouth"),
        "LipSuckLowerLeft": RouteSpec("lip_suck_lower", category="mouth"),
        "LipSuckLowerRight": RouteSpec("lip_suck_lower", category="mouth"),
        "LipSuckCornerLeft": RouteSpec("lip_suck_corner_left", category="mouth"),
        "LipSuckCornerRight": RouteSpec("lip_suck_corner_right", category="mouth"),
        "LipFunnelUpperLeft": RouteSpec("lip_funnel", category="mouth"),
        "LipFunnelUpperRight": RouteSpec("lip_funnel", category="mouth"),
        "LipFunnelLowerLeft": RouteSpec("lip_funnel", category="mouth"),
        "LipFunnelLowerRight": RouteSpec("lip_funnel", category="mouth"),
        "LipPuckerUpperLeft": RouteSpec("lip_pucker", category="mouth"),
        "LipPuckerUpperRight": RouteSpec("lip_pucker", category="mouth"),
        "LipPuckerLowerLeft": RouteSpec("lip_pucker", category="mouth"),
        "LipPuckerLowerRight": RouteSpec("lip_pucker", category="mouth"),

        # Mouth base shapes
        "MouthUpperUpLeft": RouteSpec("mouth_upper_up_left", category="mouth"),
        "MouthUpperUpRight": RouteSpec("mouth_upper_up_right", category="mouth"),
        "MouthLowerDownLeft": RouteSpec("mouth_lower_down_left", category="mouth"),
        "MouthLowerDownRight": RouteSpec("mouth_lower_down_right", category="mouth"),
        "MouthUpperDeepenLeft": RouteSpec("mouth_upper_deepen_left", category="mouth"),
        "MouthUpperDeepenRight": RouteSpec("mouth_upper_deepen_right", category="mouth"),
        "MouthUpperX": RouteSpec("mouth_x", category="mouth"),
        "MouthLowerX": RouteSpec("mouth_x", category="mouth"),
        "MouthCornerPullLeft": RouteSpec("mouth_smile_left", category="mouth"),
        "MouthCornerPullRight": RouteSpec("mouth_smile_right", category="mouth"),
        "MouthCornerSlantLeft": RouteSpec("mouth_corner_slant_left", category="mouth"),
        "MouthCornerSlantRight": RouteSpec("mouth_corner_slant_right", category="mouth"),
        "MouthDimpleLeft": RouteSpec("mouth_dimple_left", category="mouth"),
        "MouthDimpleRight": RouteSpec("mouth_dimple_right", category="mouth"),
        "MouthFrownLeft": RouteSpec("mouth_frown_left", category="mouth"),
        "MouthFrownRight": RouteSpec("mouth_frown_right", category="mouth"),
        "MouthStretchLeft": RouteSpec("mouth_stretch_left", category="mouth"),
        "MouthStretchRight": RouteSpec("mouth_stretch_right", category="mouth"),
        "MouthRaiserUpper": RouteSpec("mouth_raiser_upper", category="mouth"),
        "MouthRaiserLower": RouteSpec("mouth_raiser_lower", category="mouth"),
        "MouthPressLeft": RouteSpec("mouth_press_left", category="mouth"),
        "MouthPressRight": RouteSpec("mouth_press_right", category="mouth"),
        "MouthTightenerLeft": RouteSpec("mouth_tightener_left", category="mouth"),
        "MouthTightenerRight": RouteSpec("mouth_tightener_right", category="mouth"),

        # Tongue base shapes
        "TongueOut": RouteSpec("tongue_out", category="mouth"),
        "TongueX": RouteSpec("tongue_x", category="mouth"),
        "TongueY": RouteSpec("tongue_y", category="mouth"),
        "TongueRoll": RouteSpec("tongue_roll", category="mouth"),
        "TongueArchY": RouteSpec("tongue_arch_y", category="mouth"),
        "TongueShape": RouteSpec("tongue_shape", category="mouth"),
        "TongueTwistLeft": RouteSpec("tongue_twist_left", category="mouth"),
        "TongueTwistRight": RouteSpec("tongue_twist_right", category="mouth"),

        # Simplified mouth/lip shapes
        "MouthX": RouteSpec("mouth_x", category="mouth", fidelity="simplified"),
        "MouthUpperUp": RouteSpec("mouth_upper_up", category="mouth", fidelity="simplified"),
        "MouthLowerDown": RouteSpec("mouth_lower_down", category="mouth", fidelity="simplified"),
        "MouthOpen": RouteSpec("mouth_open", category="mouth", fidelity="simplified"),
        "MouthSmileLeft": RouteSpec("mouth_smile_left", category="mouth", fidelity="simplified"),
        "MouthSmileRight": RouteSpec("mouth_smile_right", category="mouth", fidelity="simplified"),
        "MouthSadLeft": RouteSpec("mouth_sad_left", category="mouth", fidelity="simplified"),
        "MouthSadRight": RouteSpec("mouth_sad_right", category="mouth", fidelity="simplified"),
        "SmileFrownLeft": RouteSpec("smile_frown_left", category="mouth", fidelity="simplified"),
        "SmileFrownRight": RouteSpec("smile_frown_right", category="mouth", fidelity="simplified"),
        "SmileFrown": RouteSpec("smile_frown", category="mouth", fidelity="simplified"),
        "SmileSadLeft": RouteSpec("smile_sad_left", category="mouth", fidelity="simplified"),
        "SmileSadRight": RouteSpec("smile_sad_right", category="mouth", fidelity="simplified"),
        "SmileSad": RouteSpec("smile_sad", category="mouth", fidelity="simplified"),
        "LipSuckUpper": RouteSpec("lip_suck_upper", category="mouth", fidelity="simplified"),
        "LipSuckLower": RouteSpec("lip_suck_lower", category="mouth", fidelity="simplified"),
        "LipSuck": RouteSpec("lip_suck", category="mouth", fidelity="simplified"),
        "LipFunnelUpper": RouteSpec("lip_funnel", category="mouth", fidelity="simplified"),
        "LipFunnelLower": RouteSpec("lip_funnel", category="mouth", fidelity="simplified"),
        "LipFunnel": RouteSpec("lip_funnel", category="mouth", fidelity="simplified"),
        "LipPuckerUpper": RouteSpec("lip_pucker", category="mouth", fidelity="simplified"),
        "LipPuckerLower": RouteSpec("lip_pucker", category="mouth", fidelity="simplified"),
        "LipPucker": RouteSpec("lip_pucker", category="mouth", fidelity="simplified"),
    }

    # Canonical Pandora output key -> legacy semantic aliases.  V2 exact routes
    # above always take priority over fuzzy legacy aliases.
    ALIASES: dict[str, tuple[str, ...]] = {
        "active": ("eyetrackingactive", "eyetrackingenabled"),
        "expression_active": ("expressiontrackingactive", "facetrackingactive"),
        "lip_active": ("liptrackingactive", "mouthtrackingactive"),
        "left_x": ("eyeleftx", "lefteyex", "eyelookleftx", "eyegazeleftx"),
        "right_x": ("eyerightx", "righteyex", "eyelookrightx", "eyegazerightx"),
        "left_y": ("eyelefty", "lefteyey", "eyelooklefty", "eyegazelefty"),
        "right_y": ("eyerighty", "righteyey", "eyelookrighty", "eyegazerighty"),
        "combined_x": ("eyex", "eyesx", "eyelookx", "eyegazex"),
        "combined_y": ("eyey", "eyesy", "eyelooky", "eyegazey"),
        "left_lid": ("eyelidleft", "eyeclosedleft", "eyeblinkleft", "blinkleft", "lefteyeclosed", "lefteyelid"),
        "right_lid": ("eyelidright", "eyeclosedright", "eyeblinkright", "blinkright", "righteyeclosed", "righteyelid"),
        "combined_lid": ("eyelid", "combinedeyelid", "eyeclosed", "eyeblink", "blink"),
        "jaw_open": ("jawopen",),
        "mouth_open": ("mouthopen", "mouthopeness", "mouthopenness"),
        "mouth_closed": ("mouthclosed", "mouthclose", "lipsclosed", "lipclose"),
        "mouth_x": ("mouthx", "mouthhorizontal", "mouthleftright"),
        "mouth_smile_left": ("mouthsmileleft", "mouthcornerpullleft", "smileleft", "lipsmileleft"),
        "mouth_smile_right": ("mouthsmileright", "mouthcornerpullright", "smileright", "lipsmileright"),
        "mouth_smile_closed": ("mouthsmileclosed", "smileclosed", "closedsmile"),
        "mouth_smile_teeth": ("mouthsmileteeth", "smileteeth", "teethsmile", "grin"),
        "mouth_frown_left": ("mouthfrownleft", "frownleft", "mouthsadleft"),
        "mouth_frown_right": ("mouthfrownright", "frownright", "mouthsadright"),
        "mouth_sad_left": ("mouthsadleft",),
        "mouth_sad_right": ("mouthsadright",),
        "smile_frown_left": ("smilefrownleft",),
        "smile_frown_right": ("smilefrownright",),
        "lip_pucker": ("lippucker", "mouthpucker", "pucker", "kiss"),
        "lip_funnel": ("lipfunnel", "mouthfunnel", "funnel"),
        "tongue_out": ("tongueout",),
        "xverse_cheek_puff_left": ("cheekpuffleft",),
        "xverse_cheek_puff_right": ("cheekpuffright",),
        "xverse_cheek_suck_left": ("cheeksuckleft",),
        "xverse_cheek_suck_right": ("cheeksuckright",),
        "xverse_jaw_forward": ("jawforward",),
        "xverse_jaw_left": ("jawleft",),
        "xverse_jaw_right": ("jawright",),
        "xverse_nose_sneer_left": ("nosesneerleft",),
        "xverse_nose_sneer_right": ("nosesneerright",),
        "xverse_mouth_left": ("mouthleft",),
        "xverse_mouth_right": ("mouthright",),
        "xverse_mouth_roll_upper": ("mouthrollupper",),
        "xverse_mouth_roll_lower": ("mouthrolllower",),
        "xverse_mouth_shrug_upper": ("mouthshrugupper",),
        "xverse_mouth_shrug_lower": ("mouthshruglower",),
        "xverse_mouth_dimple_left": ("mouthdimpleleft", "dimpleleft"),
        "xverse_mouth_dimple_right": ("mouthdimpleright", "dimpleright"),
        "xverse_mouth_upper_up_left": ("mouthupperupleft", "upperlipupleft"),
        "xverse_mouth_upper_up_right": ("mouthupperupright", "upperlipupright"),
        "xverse_mouth_lower_down_left": ("mouthlowerdownleft", "lowerlipdownleft"),
        "xverse_mouth_lower_down_right": ("mouthlowerdownright", "lowerlipdownright"),
        "xverse_mouth_press_left": ("mouthpressleft", "lippressleft"),
        "xverse_mouth_press_right": ("mouthpressright", "lippressright"),
        "xverse_mouth_stretch_left": ("mouthstretchleft", "lipstretchleft"),
        "xverse_mouth_stretch_right": ("mouthstretchright", "lipstretchright"),
        "xverse_tongue_up": ("tongueup",),
        "xverse_tongue_down": ("tonguedown",),
        "xverse_tongue_left": ("tongueleft",),
        "xverse_tongue_right": ("tongueright",),
        "xverse_tongue_roll": ("tongueroll",),
        "xverse_tongue_bend_down": ("tonguebenddown",),
        "xverse_tongue_curl_up": ("tonguecurlup",),
        "xverse_tongue_squish": ("tonguesquish",),
        "xverse_tongue_flat": ("tongueflat",),
        "xverse_tongue_twist_left": ("tonguetwistleft",),
        "xverse_tongue_twist_right": ("tonguetwistright",),
    }

    # Optional avatar toggles which disable hand-driven facial expressions or
    # explicitly enable a face-tracking mode.  Pandora never overwrites
    # GestureLeft/GestureRight themselves, so hand and finger animation remains
    # intact.  These routes only become active when an avatar exposes a clearly
    # named custom parameter.
    GESTURE_GUARD_ALIASES: tuple[dict[str, Any], ...] = (
        {"aliases": ("disablefacegestures", "disablefacialgestures", "blockfacegestures",
                     "facegesturelock", "facialgesturelock", "gesturefacelock"),
         "active_value": True, "mode": "disable"},
        {"aliases": ("facegestures", "facialgestures", "gestureexpressions",
                     "enablefacegestures", "enablefacialgestures"),
         "active_value": False, "mode": "inverse_enable"},
        {"aliases": ("facetracking", "facetrackingenable", "facetrackingenabled",
                     "enablefacetracking", "ftenable", "ftenabled", "vrcft",
                     "vrcfacetracking"),
         "active_value": True, "mode": "face_tracking"},
    )

    # Positive-only ARKit/PerfectSync pairs which represent one signed axis.
    SPLIT_PAIR_ALIASES: tuple[dict[str, Any], ...] = (
        {"source_key": "left_x", "positive": ("eyelookinleft",), "negative": ("eyelookoutleft",)},
        {"source_key": "right_x", "positive": ("eyelookoutright",), "negative": ("eyelookinright",)},
        {"source_key": "left_y", "positive": ("eyelookupleft",), "negative": ("eyelookdownleft",)},
        {"source_key": "right_y", "positive": ("eyelookupright",), "negative": ("eyelookdownright",)},
    )

    @staticmethod
    def normalize(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(text).lower())

    @staticmethod
    def normalized_value_type(value_type: Any, value: Any = None) -> str:
        """Normalize legacy JSON and OSCQuery type spellings.

        OSCQuery commonly reports OSC typetags (``f``, ``i``, ``T`` or ``F``)
        rather than words such as ``Float`` and ``Bool``.  Treating ``T/F`` as
        unknown was the reason optimized Fermata-style Bool groups were visible
        in VRChat but absent from Pandora's adapter report.
        """
        if isinstance(value, bool):
            return "Bool"
        raw_text = str(value_type or "").strip()
        # OSC typetags are case-sensitive: lowercase ``f`` is a Float while
        # uppercase ``T``/``F`` are the no-payload Boolean tags. Preserve that
        # distinction before normalizing word-style type names. OSCQuery tools
        # may include the leading typetag comma, so remove punctuation without
        # changing case first.
        case_compact = re.sub(r"[^A-Za-z0-9]", "", raw_text)
        if case_compact in {"T", "F"}:
            return "Bool"
        if case_compact in {"f", "d"}:
            return "Float"
        if case_compact in {"i", "h"}:
            return "Int"
        text = raw_text.lower()
        compact = re.sub(r"[^a-z0-9]", "", text)
        if compact in {"bool", "boolean", "true", "false"}:
            return "Bool"
        if compact in {"i", "int", "integer", "h", "long"}:
            return "Int"
        if compact in {"f", "float", "double", "d"}:
            return "Float"
        if "bool" in compact:
            return "Bool"
        if "int" in compact:
            return "Int"
        return "Float"

    @staticmethod
    def binary_leaf_parts(leaf: str) -> tuple[str, str] | None:
        match = re.match(r"^(.*?)(1|2|4|8|16|32|64|128)$", str(leaf), flags=re.IGNORECASE)
        if match:
            return match.group(1), match.group(2)
        match = re.match(r"^(.*?)(Negative)$", str(leaf), flags=re.IGNORECASE)
        if match:
            return match.group(1), "Negative"
        return None

    @staticmethod
    def parameter_path(name: str, address: str) -> str:
        address = str(address or "").replace("\\", "/").strip()
        if address.startswith("/avatar/parameters/"):
            return address[len("/avatar/parameters/"):].strip("/")
        return str(name or "").replace("\\", "/").strip("/")

    @classmethod
    def v2_leaf(cls, path: str) -> str:
        parts = [part for part in str(path or "").replace("\\", "/").split("/") if part]
        for index, part in enumerate(parts):
            if part.lower() == "v2" and index + 2 == len(parts):
                return parts[index + 1]
        return ""

    @staticmethod
    def transform_value(transform: str, value: Any) -> float | bool:
        """Apply a route's documented presentation transform."""
        if isinstance(value, bool):
            return value
        try:
            number = float(value)
        except Exception:
            number = 0.0
        if transform == "eyelid_openness":
            closure = max(0.0, min(1.0, number))
            return (1.0 - closure) * 0.75
        if transform == "positive":
            return max(0.0, min(1.0, number))
        if transform == "signed":
            return max(-1.0, min(1.0, number))
        return number

    @classmethod
    def _score(cls, canonical: str, path: str, value_type: str) -> int:
        # Match one parameter, never BlinkLock, DisableBlink or .../self.
        token = cls.normalize(re.sub(r"^VF\d+_", "", path.rsplit("/",1)[-1],flags=re.I))
        if canonical == "combined_lid" and any(marker in token for marker in (
            "eyelidleft", "eyelidright", "eyeclosedleft", "eyeclosedright",
            "eyeblinkleft", "eyeblinkright", "blinkleft", "blinkright",
            "lefteyeclosed", "righteyeclosed",
        )):
            return 0
        aliases = cls.ALIASES.get(canonical, ())
        score = 0
        for alias in aliases:
            if token == alias:
                score = max(score, 100)
        lowered = str(path).lower()
        if "/v2/" in lowered:
            score += 7
        elif "ftn2" in lowered:
            score += 5
        elif "unified" in lowered or "facetracking" in lowered:
            score += 3
        normalized_type = cls.normalized_value_type(value_type).lower()
        if canonical in {"active", "expression_active", "lip_active"}:
            score += 4 if "bool" in normalized_type else 0
        elif "float" in normalized_type:
            score += 4
        elif "bool" in normalized_type:
            score -= 18
        return score

    @classmethod
    def _record(cls, item: ParameterRecord | tuple | dict) -> ParameterRecord:
        if isinstance(item, ParameterRecord):
            return item
        if isinstance(item, dict):
            return ParameterRecord(
                str(item.get("name", "")), str(item.get("address", "")),
                str(item.get("type", item.get("value_type", "Float"))),
                item.get("value"),
            )
        values = list(item)
        return ParameterRecord(
            str(values[0] if len(values) > 0 else ""),
            str(values[1] if len(values) > 1 else ""),
            str(values[2] if len(values) > 2 else "Float"),
            values[3] if len(values) > 3 else None,
        )

    @classmethod
    def detect(cls, records: Iterable[ParameterRecord | tuple | dict]) -> dict[str, Any]:
        normalized_records: list[ParameterRecord] = []
        for item in records:
            record = cls._record(item)
            path = record.name.strip("/") or cls.parameter_path(record.name, record.address)
            address = record.address or ("/avatar/parameters/" + path if path else "")
            if (path and str(address).startswith("/") and not str(address).startswith(("/tracking/", "/input/", "/chatbox/"))
                    and not any(c in address for c in " *?[],{}#\x00")
                    and cls.normalized_value_type(record.value_type,record.value) in ("Bool","Float")):
                normalized_records.append(ParameterRecord(
                    path, str(address),
                    cls.normalized_value_type(record.value_type, record.value),
                    record.value,
                ))

        candidates: dict[str, tuple[int, ParameterRecord]] = {}
        parameter_names: list[str] = []
        exact_v2_routes: list[dict[str, Any]] = []
        boolean_routes: list[dict[str, Any]] = []
        gesture_guard_routes: list[dict[str, Any]] = []
        unsupported_v2: list[str] = []
        types = {r.address:r.value_type for r in normalized_records}
        specs = {cls.normalize(k):v for k,v in cls.V2_ROUTE_CATALOG.items()}
        alias_map = {}
        for key,aliases in cls.ALIASES.items():
            for alias in aliases:
                alias_map.setdefault(alias,key)
        alias_map.update({"eyesquintleft":"left_squint","eyesquintright":"right_squint",
                          "eyesquint":"combined_squint","isblink":"combined_closure"})

        for record in normalized_records:
            parameter_names.append(record.name)
            leaf = re.sub(r"^VF\d+_","",record.name.split("/")[-1],flags=re.I)
            token = cls.normalize(leaf)
            if token:
                spec = specs.get(token)
                if spec is None and token in alias_map:
                    key = alias_map[token]
                    if key.endswith("_lid") and ("blink" in token or "closed" in token):
                        key=key.replace("_lid","_closure")
                    if key=="combined_closure":
                        key="bilateral_blink"
                    spec=RouteSpec(key,category="legacy")
                is_bool = cls.normalized_value_type(record.value_type, record.value) == "Bool"
                binary_parts = cls.binary_leaf_parts(leaf)
                if spec is not None and not is_bool:
                    exact_v2_routes.append({
                        "source_key": spec.source_key,
                        "transform": spec.transform,
                        "address": record.address,
                        "parameter": record.name,
                        "category": spec.category,
                        "fidelity": spec.fidelity,
                    })
                elif spec is not None and is_bool:
                    boolean_routes.append({
                        "source_key": spec.source_key,
                        "transform": spec.transform,
                        "address": record.address,
                        "parameter": record.name,
                        "threshold": 0.5,
                        "category": spec.category,
                        "fidelity": spec.fidelity,
                    })
                elif spec is None and binary_parts is None and cls.v2_leaf(record.name):
                    unsupported_v2.append(f"v2/{leaf}")

            for guard in cls.GESTURE_GUARD_ALIASES:
                matched_alias = next((alias for alias in guard["aliases"] if token==alias), "")
                if matched_alias:
                    gesture_guard_routes.append({
                        "address": record.address,
                        "active_value": bool(guard["active_value"]),
                        "mode": str(guard["mode"]),
                        "parameter": record.name,
                        "value_type": cls.normalized_value_type(record.value_type, record.value),
                    })
                    break

            for canonical in ([alias_map[token]] if token in alias_map else []):
                score = cls._score(canonical, record.name, record.value_type)
                if score < 70:
                    continue
                previous = candidates.get(canonical)
                if previous is None or score > previous[0]:
                    candidates[canonical] = (score, record)

        addresses = {key: value.address for key, (_, value) in candidates.items()}
        direct_scores = {key: score for key, (score, _) in candidates.items()}

        # Binary groups support any exact VRCFT v2 route, not merely a short list.
        raw_groups: dict[str, dict[str, Any]] = {}
        for record in normalized_records:
            if cls.normalized_value_type(record.value_type, record.value) != "Bool":
                continue
            leaf = record.name.split("/")[-1]
            bit_match = re.match(r"^(.*?)(1|2|4|8|16|32|64|128)$", leaf, flags=re.IGNORECASE)
            sign_match = re.match(r"^(.*?)(Negative)$", leaf, flags=re.IGNORECASE)
            if bit_match:
                base_leaf = bit_match.group(1)
                group_key = (record.name.rpartition("/")[0], cls.normalize(base_leaf))
                group = raw_groups.setdefault(group_key, {"base_leaf": base_leaf, "bits": {}, "negative": "", "path": record.name})
                group["bits"][bit_match.group(2)] = record.address
            elif sign_match:
                base_leaf = sign_match.group(1)
                group_key = (record.name.rpartition("/")[0], cls.normalize(base_leaf))
                group = raw_groups.setdefault(group_key, {"base_leaf": base_leaf, "bits": {}, "negative": "", "path": record.name})
                group["negative"] = record.address

        quantized_routes: list[dict[str, Any]] = []
        for group in raw_groups.values():
            bits = dict(group.get("bits", {}))
            if len(bits) < 2 or sorted(map(int,bits)) != [1<<i for i in range(len(bits))]:
                continue
            base_leaf = str(group.get("base_leaf", ""))
            spec = specs.get(cls.normalize(base_leaf))
            if spec is None:
                # Legacy binary groups are resolved through aliases.
                normalized_base = cls.normalize(base_leaf)
                source_key = ""
                for canonical, aliases in cls.ALIASES.items():
                    if normalized_base in aliases:
                        source_key = canonical
                        break
                if not source_key:
                    continue
                transform = "identity"
                category = "legacy"
                fidelity = "legacy"
            else:
                source_key = spec.source_key
                transform = spec.transform
                category = spec.category
                fidelity = spec.fidelity
            signed_sources = {
                "left_x", "right_x", "left_y", "right_y", "combined_x", "combined_y",
                "jaw_x", "jaw_z", "mouth_x", "cheek_puff_suck_left", "cheek_puff_suck_right",
                "cheek_puff_suck", "tongue_x", "tongue_y", "tongue_arch_y", "tongue_shape",
                "smile_frown_left", "smile_frown_right", "smile_frown",
                "smile_sad_left", "smile_sad_right", "smile_sad",
                "brow_expression_left", "brow_expression_right", "brow_expression",
            }
            quantized_routes.append({
                "source_key": source_key,
                "transform": transform,
                "bits": bits,
                "negative": str(group.get("negative", "")),
                "signed": bool(group.get("negative")) or source_key in signed_sources,
                "base": base_leaf,
                "category": category,
                "fidelity": fidelity,
            })

        split_routes: list[dict[str, str]] = []
        by_prefix = {}
        split_tokens={a for d in cls.SPLIT_PAIR_ALIASES for a in d["positive"]+d["negative"]}
        for record in normalized_records:
            prefix,_,name=record.name.rpartition("/")
            if cls.normalize(name) in split_tokens and record.value_type=="Float":
                by_prefix.setdefault(prefix,{})[cls.normalize(name)]=record.address
        for by_token,definition in ((group,pair) for group in by_prefix.values() for pair in cls.SPLIT_PAIR_ALIASES):
            positive = next((by_token[token] for token in definition["positive"] if token in by_token), "")
            negative = next((by_token[token] for token in definition["negative"] if token in by_token), "")
            if positive and negative:
                split_routes.append({
                    "source_key": str(definition["source_key"]),
                    "positive": positive,
                    "negative": negative,
                })

        # De-duplicate exact routes by address while preserving the highest-fidelity
        # description (base before simplified).
        route_by_address: dict[str, dict[str, Any]] = {}
        for route in exact_v2_routes:
            address = str(route.get("address", ""))
            previous = route_by_address.get(address)
            if previous is None or (previous.get("fidelity") == "simplified" and route.get("fidelity") == "base"):
                route_by_address[address] = route
        derived_routes = list(route_by_address.values())

        bool_by_address = {str(route.get("address", "")): route for route in boolean_routes}
        boolean_routes = list(bool_by_address.values())
        guard_by_address = {str(route.get("address", "")): route for route in gesture_guard_routes}
        gesture_guard_routes = list(guard_by_address.values())

        # EchoFT and other optimized avatars may offer floats and matching
        # bit groups. Prefer the continuous input instead of sending both.
        floating={(r["source_key"],r["transform"]) for r in derived_routes}
        quantized_routes=[r for r in quantized_routes if (r["source_key"],r["transform"]) not in floating]
        destinations=set(addresses.values())
        for route in derived_routes + boolean_routes + gesture_guard_routes:
            destinations.add(route["address"])
        for route in quantized_routes:
            destinations.update(route["bits"].values())
            destinations.add(route["negative"])
        for route in split_routes:
            destinations.update((route["positive"],route["negative"]))
        groups = (len(addresses) + len(derived_routes) + len(boolean_routes)
                  + len(quantized_routes) + len(split_routes))
        exact_count = len(derived_routes) + len(boolean_routes) + len(quantized_routes)
        score_values = list(direct_scores.values())
        confidence = 0.0
        if groups:
            legacy_confidence = (sum(score_values) / max(1, len(score_values))) / 104.0 if score_values else 0.0
            exact_confidence = min(1.0, exact_count / 18.0)
            breadth = min(1.0, groups / 30.0)
            confidence = min(1.0, exact_confidence * 0.58 + legacy_confidence * 0.22 + breadth * 0.20)

        categories: dict[str, int] = {}
        fidelity_counts: dict[str, int] = {}
        for route in derived_routes + boolean_routes + quantized_routes:
            category = str(route.get("category", "other"))
            fidelity = str(route.get("fidelity", "other"))
            categories[category] = categories.get(category, 0) + 1
            fidelity_counts[fidelity] = fidelity_counts.get(fidelity, 0) + 1

        return {
            "addresses": addresses,
            "route_types": {k:types[k] for k in sorted(destinations) if k in types},
            "parameter_names": parameter_names,
            "direct_scores": direct_scores,
            "derived_routes": derived_routes,
            "boolean_routes": boolean_routes,
            "quantized_routes": quantized_routes,
            "split_routes": split_routes,
            "gesture_guard_routes": gesture_guard_routes,
            "confidence": float(confidence),
            "matched_count": groups,
            "exact_v2_count": exact_count,
            "unsupported_v2": sorted(set(unsupported_v2)),
            "category_counts": categories,
            "fidelity_counts": fidelity_counts,
        }
