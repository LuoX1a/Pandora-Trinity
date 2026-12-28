"""Independent, device-bound blink calibration. A lid record cannot authorize gaze."""
from copy import deepcopy
import json

from . import CLASSIC_CONTRACT
from .eye_dynamics import AREA_CONTRACT, CAMERAS, SIZE, references_ok
from .ritnet_inference import INPUT_CONTRACT

VERSION="trinity_lids_v1"


def binding(key):
    # RITNet always sees full oriented frames. Classic's ROI is irrelevant.
    if not key:
        return None
    items=json.loads(key)
    if (len(items)!=12 or items[:4]!=["unity_openxr_v1",CLASSIC_CONTRACT,INPUT_CONTRACT,AREA_CONTRACT]
            or not items[5]):
        return None
    return json.dumps([VERSION,INPUT_CONTRACT,AREA_CONTRACT,*items[5:9]])


def valid(record):
    try:
        if (not isinstance(record,dict) or record.get("kind")!=VERSION
                or record["input_contract"]!=INPUT_CONTRACT or record["models"]!={}
                or record["gaze_contract"]!=CLASSIC_CONTRACT
                or not references_ok(record)):
            return False
        for k in CAMERAS:
            ref=record["references"][k]
            c=ref["closed"]
            if (ref["partial_source"]!="measured_descent" or c["mid_px"]!=ref["squint"]
                    or c["descent_count"]<2 or c["count"]<14):
                return False
        return True
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,ArithmeticError):
        return False


def from_exercises(ex):
    if not ex.compact or ex.name!="GAZE" or ex.pending or len(ex.single_winks)!=2:
        return None
    p=dict(kind=VERSION,input_contract=INPUT_CONTRACT,area_contract=AREA_CONTRACT,
           gaze_contract=CLASSIC_CONTRACT,models={},mapping=ex.confirmations[0],
           references=ex.refs,confirmations=ex.confirmations,single_winks=ex.single_winks,
           baseline={k:dict(open=r["natural"]["value"]/SIZE) for k,r in ex.refs.items()},
           lids={k:dict(closed=r["closed"]["value"]/SIZE,partial=r["squint"]/SIZE)
                 for k,r in ex.refs.items()})
    return deepcopy(p) if valid(p) else None


def extract(profile):
    """Only import the lid part of a previously validated Classic profile."""
    from .vr_calibration import vr_profile_ok
    if not profile or not vr_profile_ok(profile):
        return None
    p={k:deepcopy(profile[k]) for k in ("input_contract","area_contract","gaze_contract",
       "mapping","references","confirmations","single_winks","baseline","lids") if k in profile}
    p.update(kind=VERSION,models={})
    return p if valid(p) else None


def restore(ex,p):
    if not valid(p):
        raise ValueError("invalid eyelid references")
    ex.refs=deepcopy(p["references"])
    ex.confirmations=deepcopy(p["confirmations"])
    ex.single_winks=deepcopy(p.get("single_winks",{}))
    ex.index=ex.sequence.index("GAZE")
    ex.reset()
