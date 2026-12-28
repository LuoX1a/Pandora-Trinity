"""Projection regression and profile safety. These are deterministic fixtures only."""
import json
import unittest
from copy import deepcopy

import numpy as np
from pandora.trinity.ocular_calibration import TARGETS,fit_model,predict
from pandora.trinity.vr_calibration import fit_pupil_model,vertical_consensus,vr_profile_ok
from pandora.trinity.eye_dynamics import PersonalRuntime
from test_ritnet_pupil_route import route
from test_jailbreak import obs

def anchors(bend=.25):
    return {(x,y):[.5+.16*x,.5+.17*(y-bend*x*x),.12,.11,.7,.89] for x,y in TARGETS}

def row(features):
    return dict(features=features,kind="ritnet_pupil",valid=True,t=1.,q=.9,id=1000)

def reference(shift,observed):
    return dict(delta_y=shift,observed_y=observed,requested_y=shift+observed,spread_deg=.45)

class ProjectionTests(unittest.TestCase):
    def test_linear_and_sparse_agree_with_r4(self):
        cases=[anchors(0.)]
        for key in TARGETS:
            d=anchors()
            d.pop(key)
            cases.append(d)
        for data in cases:
            self.assertEqual(fit_pupil_model(data),fit_model(data,minimum=6))

    def test_curve_must_improve_cross_validation(self):
        points=anchors()
        before=deepcopy(points)
        model=fit_pupil_model(points)
        c=model['lateral_curve']
        self.assertLess(c['loo_deg'],.95*c['linear_loo_deg'])
        self.assertLessEqual(c["worst_deg"],c["linear_worst_deg"])
        self.assertEqual(points,before)
        self.assertEqual(len(model["weights"]),7)
        self.assertIsNone(predict(model,dict(row(points[(0.,0.)]),valid=False)))
        self.assertIsNone(predict(model,None))
        self.assertIsNone(predict(model,row([4.,.5,.12,.11,.7,.89])))

    def test_curve_saturates_only_added_term(self):
        model=fit_pupil_model(anchors())
        c=model["lateral_curve"]
        for bound,sign in (("low",-1),("high",1)):
            start=np.array(model["mean"])
            start[0]+=model["scale"][0]*c[bound]
            after=start.copy()
            after[0]+=sign*.1*model["scale"][0]
            difference=np.subtract(predict(model,row(after)),predict(model,row(start)))
            np.testing.assert_allclose(difference,sign*.1*np.array(model["weights"][0]),atol=1e-10)

    def test_json_round_trip_variant_does_not_enable_invalid_profile(self):
        p=route(lambda m,k:k=="eye1").profile()
        self.assertTrue(vr_profile_ok(p))
        p["models"]["eye2"]=fit_pupil_model(anchors())
        original=deepcopy(p)
        p=json.loads(json.dumps(p))
        self.assertTrue(vr_profile_ok(p))
        valid=row(anchors()[(0,0)])
        current=PersonalRuntime().update(p,dict(eye2=valid),dict(eye2=obs(1.,10000)),1.)
        self.assertEqual(current["mode"],"monocular_right")
        self.assertIsNone(current["eyes"]["left"]["measured_gaze"])
        self.assertEqual(current["gaze"],predict(original["models"]["eye2"],valid))
        for field,value in (("mean_square",float("nan")),("low",.6),("high",4.),
                            ("loo_deg",90.),("worst_deg",90.)):
            altered=deepcopy(p)
            altered["models"]["eye2"]["lateral_curve"][field]=value
            self.assertFalse(vr_profile_ok(altered))
        for action in ("delete","short","incomplete","bad_final"):
            altered=deepcopy(p)
            if action=="delete":del altered["models"]["eye2"]["lateral_curve"]
            if action=="short":altered["models"]["eye2"]["weights"].pop()
            if action=="incomplete":altered["fit_points"]["eye2"].pop()
            if action=="bad_final":altered["final_eye"]["eye2"]["median_deg"]=4.
            self.assertFalse(vr_profile_ok(altered))

    def test_single_reference_requires_corroboration(self):
        m=dict(bias=[.04,.1])
        c=reference(-.14,.5)
        d=reference(-.09,.96)
        result,info=vertical_consensus(m,dict(center=c,down=d))
        self.assertEqual(info["method"],"center_plus_down")
        self.assertAlmostEqual(result["bias"][1],-.015)
        self.assertEqual(result["bias"][0],.04)
        self.assertEqual(m,dict(bias=[.04,.1]))
        for flawed in (reference(.09,.96),reference(-.09,.51),reference(-.01,.97),
                       dict(d,spread_deg=2.),reference(-.32,1.2)):
            result,info=vertical_consensus(m,dict(center=c,down=flawed))
            self.assertEqual(info["method"],"center_only")
            self.assertAlmostEqual(result["bias"][1],-.04)
        self.assertIsNone(vertical_consensus(m,dict(down=d)))
        self.assertEqual(vertical_consensus(m,dict(center=c,down=d),paired=False)[1]["method"],"center_only")
        self.assertEqual(vertical_consensus(m,dict(center=c,up=reference(-.09,-.2)))[1]["method"],"center_plus_up")

    def test_quantization_at_center_is_not_evidence_of_bias(self):
        c=dict(reference(.00001,0.),spread_deg=0.)
        d=dict(reference(.1,.5),spread_deg=0.)
        result,info=vertical_consensus(dict(bias=[0.,0.]),dict(center=c,down=d))
        self.assertEqual(info["method"],"center_only")
        self.assertAlmostEqual(result["bias"][1],.00001)

    def test_failed_unseen_eye_is_not_fused(self):
        m=route(lambda m,k:k=="eye1" and m.step.kind=="check_pair")
        self.assertTrue(m.complete)
        p=m.profile()
        self.assertTrue(vr_profile_ok(p))
        self.assertEqual(p["gaze_mode"],"monocular")
        self.assertEqual(set(p["models"]),{"eye2"})
        self.assertIsNone(p["binocular_error"])

