"""Native VRChat OSC messages, independent of the active avatar's parameter list."""
from math import isfinite, hypot
from .vr_calibration import SCALE
from .ocular_calibration import MAX_SKEW

CENTER = "/tracking/eye/CenterVec"
CLOSURE = "/tracking/eye/EyesClosedAmount"


def _ray(x,y):
    x,y=float(x*SCALE[0]),float(y*SCALE[1])
    if isfinite(x) and isfinite(y):
        length=hypot(x,y,1.)
        return [x/length,y/length,1./length]


def simulated_eyes(snapshot,sample):
    """Test-only adapter. No camera identifiers, profiles or calibration samples."""
    keys=set()
    messages={}
    if not sample or not snapshot.get("simulated") or not snapshot.get("active"):
        return keys,messages
    sides=[s for s in ("left","right") if getattr(sample,s+"_valid")]
    for side in sides:
        keys.update((side+"_lid",side+"_squint"))
    if len(sides)==2:
        keys.update(("combined_lid","combined_squint"))
        messages[CLOSURE]=min(snapshot["left_closure"],snapshot["right_closure"])
    visible=[s for s in sides if getattr(sample,s+"_pupil_visible")]
    if visible:
        x,y=(sum(snapshot[s+"_"+axis] for s in visible)/len(visible) for axis in ("x","y"))
        vector=_ray(x,y)
        if vector is not None:
            messages[CENTER]=vector
            keys.update(("left_x","left_y","right_x","right_y","combined_y"))
            # The timeline uses screen Y (up is negative). Avatar Y is up.
            for side in ("left","right"):
                snapshot[side+"_y"]=-snapshot[side+"_y"]
    return keys,messages


def native_eyes(output, keys):
    if not output:
        return {}
    messages = {}
    # Use the actual binocular fusion (or the measured monocular ray).
    # These are the original VR model coordinates, before the avatar Y flip.
    point = output.get("gaze")
    if point is not None and "combined_y" in keys:
        vector=_ray(*point)
        if vector is not None:
            messages[CENTER]=vector
    if "combined_lid" in keys:
        eyes=output["eyes"]
        times=output.get("lid_times",{})
        stamps=[times.get(eyes[k]["camera"]) for k in ("left","right")]
        values=[eyes[k]["openness"] for k in ("left","right")]
        if (None not in stamps and abs(stamps[0]-stamps[1])<=MAX_SKEW and
                all(v is not None and 0<=v<=1 for v in values)):
            # This route controls BOTH eyelids. A wink must not close the open eye.
            messages[CLOSURE]=float(1.-max(values))
    return messages

