"""Deterministic avatar projections from the available Babble 2.0.5 channels.

Only applied to the OSC copy. No state, network calls, or extra model runs.
"""
from math import isfinite


def face_values(unified, direct):
    values = {}
    for name, key in direct.items():
        if name not in unified:
            continue
        x=float(unified[name])
        if not isfinite(x):
            continue
        value=min(1.,max(0.,x))
        values[key]=value
        # Compatibility identifiers for direct ARKit and the v2 catalog.
        if key.startswith(("xverse_", "babble_")):
            values[key.split("_",1)[1]]=value
    for source,dest in (
        ("jaw_open","mouth_open"), ("mouth_roll_upper","lip_suck_upper"),
        ("mouth_roll_lower","lip_suck_lower"), ("mouth_shrug_upper","mouth_raiser_upper"),
        ("mouth_shrug_lower","mouth_raiser_lower"),
    ):
        if source in values:
            values[dest]=values[source]

    def difference(dest,positive,negative):
        if positive in values or negative in values:
            values[dest]=values.get(positive,0.)-values.get(negative,0.)

    difference("jaw_x","jaw_right","jaw_left")
    difference("mouth_x","mouth_right","mouth_left")
    difference("tongue_x","tongue_right","tongue_left")
    difference("tongue_y","tongue_up","tongue_down")
    for suffix in ("_left","_right"):
        difference("smile_frown"+suffix,"mouth_smile"+suffix,"mouth_frown"+suffix)
        difference("cheek_puff_suck"+suffix,"cheek_puff"+suffix,"cheek_suck"+suffix)
    for key in ("mouth_upper_up","mouth_lower_down","mouth_press","mouth_dimple",
                "mouth_stretch","nose_sneer","smile_frown","cheek_puff_suck"):
        if key+"_left" in values and key+"_right" in values:
            values[key]=(values[key+"_left"]+values[key+"_right"])*.5
    if "lip_suck_upper" in values and "lip_suck_lower" in values:
        values["lip_suck"]=(values["lip_suck_upper"]+values["lip_suck_lower"])*.5
    return values

