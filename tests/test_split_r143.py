"""R14.3. No XR, camera, saved settings or OSC are required."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from pandora.trinity import CLASSIC_CONTRACT
from pandora.trinity import lid_profiles
from pandora.trinity.eye_dynamics import AREA_CONTRACT, Exercises
from pandora.trinity.ocular_calibration import predict
from pandora.trinity.ritnet_inference import INPUT_CONTRACT
from pandora.trinity.vr_session import Trial, demo_boundary
from pandora.trinity.vr_words import words
from test_jailbreak import refs


def device(roi=20,rotation=0):
    return json.dumps(["unity_openxr_v1",CLASSIC_CONTRACT,INPUT_CONTRACT,AREA_CONTRACT,"range",
                       "unit-A",rotation,0,"user1",[[0,0,640,480],roi],"cfg","classic_extent_v1"])


class Display(unittest.TestCase):
    def setUp(self):
        self.model=dict(mean=[0]*6,scale=[1]*6,weights=[[0,0]]*6,bias=[1.65,.4],
                        classic_shape=dict(width_max=.14,fill_min=.48))
        self.p=dict(models={"eye2":self.model})
        self.r=dict(t=5.,id=8,generation=1,kind="classic_pupil",q=.8,
                    features=[.5,.4,.09,.09,.7,.9],valid=True)
        self.l=dict(t=5.,id=8,generation=1,pupil=1200)
        self.eye=dict(camera="eye2",closed=False,raw_openness=.75)
        self.out=dict(eyes={"right":self.eye},gaze=None)

    def edge(self):
        return demo_boundary(self.p,self.out,{"eye2":self.r},{"eye2":self.l},5.02)

    def test_boundary_does_not_change_prediction_or_observation(self):
        saved=copy.deepcopy(self.out)
        self.assertIsNone(predict(self.model,self.r))
        self.assertAlmostEqual(self.edge()[0],1.35)
        self.assertEqual(self.out,saved)
        self.assertIsNone(predict(self.model,self.r))
        self.model["bias"]=[.2,.4]
        self.assertIsNone(self.edge())
        self.assertEqual(predict(self.model,self.r),[.2,.4])

    def test_never_recover_invalid_or_closed(self):
        for obj,changes in ((self.eye,dict(closed=True)),(self.eye,dict(raw_openness=.16)),
                            (self.r,dict(t=4.6)),(self.r,dict(valid=False)),(self.r,dict(q=.01)),
                            (self.l,dict(pupil=0)),(self.l,dict(id=9)),(self.r,dict(generation=0)),
                            (self.r,dict(features=[.5,.4,.3,.05,.2,.7]))):
            old=dict(obj)
            obj.update(changes)
            self.assertIsNone(self.edge())
            obj.update(old)

    def test_incomplete_has_no_admission(self):
        e=Exercises(True)
        self.assertIsNone(lid_profiles.from_exercises(e))
        with self.assertRaises(ValueError):
            Trial(Mock(),Mock(),Mock(),classic=True,compact=True,scope="gaze",lid_record={})
        self.assertEqual(lid_profiles.binding(device()),lid_profiles.binding(device(25)))
        self.assertNotEqual(lid_profiles.binding(device()),lid_profiles.binding(device(rotation=180)))

    def test_retry_never_inserts_false_action_cue(self):
        tr=Trial(Mock(),Mock(),Mock(),classic=True,compact=True,scope="lids",save_lids=Mock())
        tr.mode="exercise"
        tr.exercise.index=tr.exercise.first_wink
        tr.exercise.refs=refs()
        tr.retry_closed("await_open_pair",10.)
        self.assertEqual(tr.message,"RETRY_LEFT")
        self.assertFalse(tr.recenter)
        tr.next_screen()
        self.assertEqual(tr.activity,"LEFT")
        self.assertTrue(tr.cue()["waitOpen"])
        self.assertFalse(tr.cue()["closing"])
        self.assertEqual(tr.cue()["meters"],0.)

    def test_center_reuses_lids_and_counts_unique_paired_samples(self):
        from test_jailbreak import obs
        e=Exercises(True)
        e.refs=refs()
        before=copy.deepcopy(e.refs)
        e.center_samples=20
        def pair(i,area):
            rows={k:dict(obs(10+i*.04,area),pupil=600 if area>5000 else 0)
                  for k in ("eye1","eye2")}
            return e.feed(rows,dict.fromkeys(rows,True),.04)
        for i in range(12):
            self.assertIsNone(pair(i,1100))
        for i in range(12,31):self.assertIsNone(pair(i,8000))
        self.assertIsNone(pair(30,8000))
        self.assertEqual(e.name,"RELAX")
        self.assertEqual(pair(31,8000),"next")
        self.assertEqual(e.name,"GAZE")
        self.assertEqual(e.refs,before)

    def test_lid_transaction_rolls_back_failure(self):
        from pandora_legacy_v4_1_1 import PandoraApp
        from unittest.mock import patch
        key=device()
        old={"mapping":{"left":"eye1","right":"eye2"}}
        owner=SimpleNamespace(ocular_key=lambda:key,ocular_profiles={key:old},
            lid_profiles={lid_profiles.binding(key):old},ocular_assignments={key:old["mapping"]},
            mark_state_dirty=Mock(),save_persistent_state=Mock(return_value=False))
        with patch.object(lid_profiles,"valid",return_value=True):
            self.assertFalse(PandoraApp.commit_lid_profile(owner,{"mapping":{"left":"eye2","right":"eye1"}}))
        self.assertEqual(owner.ocular_profiles[key],old)
        self.assertEqual(owner.lid_profiles[lid_profiles.binding(key)],old)
        self.assertEqual(owner.ocular_assignments[key],old["mapping"])

    def test_labels_localized(self):
        for name in ("LIDS_BUTTON","GAZE_BUTTON","LIDS_HELP","GAZE_HELP","NEED_LIDS","LIDS_SAVED"):
            self.assertEqual(len({words(lang)[name] for lang in ("es","en","ja","de","zh")}),5)
