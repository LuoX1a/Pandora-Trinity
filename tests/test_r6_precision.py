"""Synthetic guardrails for R6. Real takes are only exercised by the private audit."""
from copy import deepcopy
import json
import unittest

import numpy as np

from test_r5_projection import anchors, row
from test_ritnet_pupil_route import route
from test_jailbreak import obs
from pandora.trinity.ocular_calibration import (CAMERAS, HEIGHT_FUSION,
    TARGETS, HeightStability, fit_model, predict, fusion_weights)
from pandora.trinity.eye_dynamics import PersonalRuntime
from pandora.trinity.vr_calibration import lateral_adjustment, vr_profile_ok


def example():
    data=anchors(0.)
    linear=fit_model(data)
    return data,linear,lateral_adjustment(linear,data,list(data))


def sample(t,h):
    return dict(row([.5,.5,.1,h,.8,.95]),t=t,id=round(1000*t))


class CorrectionTests(unittest.TestCase):
    def test_symmetric_and_independent_of_collection_order(self):
        data,base,enhanced=example()
        self.assertNotIn("edge_adjustment",base)
        rev=dict(reversed(list(data.items())))
        other=lateral_adjustment(base,rev,list(rev))
        self.assertEqual(enhanced,other)
        self.assertEqual(set(enhanced["edge_adjustment"]["sides"]),{"left","right"})
        for pt in TARGETS[1:3]:
            r=row(data[pt])
            before=predict(base,r)
            after=predict(enhanced,r)
            self.assertAlmostEqual(after[0],.5*(pt[0]+before[0]))

    def test_missing_or_mislabelled_cardinals_disabled(self):
        data,base,_=example()
        for pt in TARGETS[:3]:
            part=dict(data)
            part.pop(pt)
            self.assertIs(lateral_adjustment(base,part,list(part)),base)
        keys=list(data)
        keys[1],keys[2]=keys[2],keys[1]
        self.assertIs(lateral_adjustment(base,data,keys),base)
        self.assertIs(lateral_adjustment(base,data,keys[:7]),base)
        self.assertIsNone(lateral_adjustment(None,data,list(data)))

    def test_no_adjustment_outside_vertical_band_or_center(self):
        _,base,enhanced=example()
        for x,y in ((0.,0.),(0.,-.73),(.72,.88),(-.72,-.88)):
            r=row([.5+.16*x,.5+.17*y,.12,.11,.7,.89])
            np.testing.assert_allclose(predict(base,r),predict(enhanced,r),atol=1e-12)

    def test_rejects_excessive_and_outward_errors(self):
        data,base,_=example()
        for factor in (.2,1.12):
            changed=deepcopy(base)
            changed["weights"][0][0]*=factor
            self.assertIs(lateral_adjustment(changed,data,list(data)),changed)

    def test_invalid_observations_and_out_of_domain_stay_invalid(self):
        data,_,model=example()
        self.assertIsNone(predict(model,None))
        self.assertIsNone(predict(model,dict(row(data[TARGETS[1]]),valid=False)))
        self.assertIsNone(predict(model,row([2.,.5,.1,.08,.7,.8])))
        self.assertIsNone(predict(model,row([float("nan"),.5,.1,.08,.7,.8])))

    def test_profile_roundtrip_and_fail_closed(self):
        p=json.loads(json.dumps(route(lambda m,k:False).profile()))
        self.assertEqual(p["fusion"],HEIGHT_FUSION)
        self.assertTrue(vr_profile_ok(p))
        p["models"]["eye2"]=example()[2]
        self.assertTrue(vr_profile_ok(p))
        for field,invalid in (("sides",{}),("center",[0]),("vertical_span",0.),
                              ("sides",{"right":dict(span=.7,residual=[-.01,0.])}),
                              ("sides",{"left":dict(span=.7,residual=[-.9,0.])}),
                              ("center",[float("nan"),0.])):
            q=deepcopy(p)
            q["models"]["eye2"]["edge_adjustment"][field]=invalid
            self.assertFalse(vr_profile_ok(q))
        p.pop("fusion")
        self.assertFalse(vr_profile_ok(p))
        for model in p["models"].values():model.pop("edge_adjustment",None)
        self.assertTrue(vr_profile_ok(p))
        p["fusion"]="unknown"
        self.assertFalse(vr_profile_ok(p))


class FusionTests(unittest.TestCase):
    def test_stable_and_uniform_scale(self):
        for scale in (.5,1.,2.):
            h=HeightStability()
            gains=[h.update(sample(i*.04,v*scale)) for i,v in enumerate((.1,.1,.1,.05))]
            self.assertEqual(gains[:3],[1.,1.,1.])
            self.assertAlmostEqual(gains[-1],1./(1.+.08**-2*.00046875/.0875**2))

    def test_relative_floor_does_not_flatten_two_unstable_readings(self):
        self.assertEqual(fusion_weights(.9,.8,1.,1.),(.9,.8))
        a,b=fusion_weights(1.,1.,.15,.05)
        self.assertAlmostEqual(a/b,3.)
        a,b=fusion_weights(1.,1.,.01,.5)
        self.assertAlmostEqual(b/a,5.)

    def test_duplicates_gap_loss_and_generation(self):
        h=HeightStability()
        for event in ("gap","generation","loss","reverse"):
            h.clear()
            for i in range(3):
                r=sample(1.+i*.04,.1+i*.02)
                g=h.update(r,1)
            self.assertLess(g,1.)
            self.assertEqual(h.update(r,1),g)
            self.assertEqual(len(h.history),3)
            if event=="loss":
                h.update(dict(r,valid=False),1)
            t={"gap":2.,"generation":1.12,"loss":1.12,"reverse":.5}[event]
            self.assertEqual(h.update(sample(t,.11),2 if event=="generation" else 1),1.)
            self.assertEqual(len(h.history),1)

    def test_bound_memory_and_expiry(self):
        h=HeightStability()
        for i in range(120):h.update(sample(i*.005,.09))
        self.assertLessEqual(len(h.history),12)
        self.assertEqual(h.update(sample(1.,.08)),1.)
        self.assertEqual(len(h.history),1)

    def test_runtime_only_changes_joint_direction(self):
        p=route(lambda m,k:False).profile()
        for k,x in zip(CAMERAS,(-.15,.15)):
            p["models"][k]=dict(mean=[0.]*6,scale=[1.]*6,weights=[[0.,0.]]*6,bias=[x,0.])
        for active in (True,False):
            if not active:p.pop("fusion")
            runtime=PersonalRuntime()
            for i,h in enumerate((.1,.1,.04)):
                t=1.+i*.04
                lids={k:obs(t,10000) for k in CAMERAS}
                gaze=dict(eye1=sample(t,h),eye2=sample(t,.1))
                current=runtime.update(p,gaze,lids,t)
            self.assertEqual(current["mode"],"binocular")
            self.assertAlmostEqual(current["gaze"][0],.10 if active else 0.)
            self.assertEqual(current["eyes"]["left"]["measured_gaze"],[-.15,0.])
            single=runtime.update(p,dict(eye1=gaze["eye1"]),lids,t)
            self.assertEqual(single["mode"],"monocular_left")
            self.assertEqual(single["gaze"],[-.15,0.])
            self.assertIsNone(runtime.update(p,{},lids,t)["gaze"])
            self.assertIsNone(runtime.update(p,gaze,lids,t+1.)["gaze"])

