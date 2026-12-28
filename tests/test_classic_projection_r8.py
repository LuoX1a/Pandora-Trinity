"""R8 Classic. These deterministic examples exercise model selection, not human accuracy."""
from copy import deepcopy
import json
import unittest
import numpy as np

from pandora.trinity import CLASSIC_CONTRACT
from pandora.trinity.ocular_calibration import TARGETS, predict
from pandora.trinity.vr_calibration import (VRCalibration,classic_anchor,fit_classic,
    vertical_consensus,vr_profile_ok)
from test_ritnet_pupil_route import route


def fixture(sign=1, size=(640,480), jitter=False, count=9):
    points={}
    summaries=[]
    for x,y in TARGETS[:count]:
        wh=.16
        h=wh+.04*(x*x+.7*x*y-.5)
        u=.5+.14*x
        v=.5+sign*((y+.10*x*x)*.12-.25*(wh-h))
        f=[u,v,wh*size[1]/size[0],h,.68,.8]
        points[x,y]=f
        rows=[dict(valid=True,kind="classic_pupil",frame_size_px=size,
                   features=f[:3]+[h+(.01*j if jitter else 0.)]+f[4:]) for j in range(-4,5)]
        summaries.append(classic_anchor(rows))
    return points,summaries


def fitted(**kw):
    anchors,summaries=fixture(**kw)
    return fit_classic(anchors,list(anchors),summaries)


class ClassicProjectionTests(unittest.TestCase):
    def test_opposite_occlusions_independent_and_no_mutation(self):
        fits=[fitted(sign=s) for s in (1,-1)]
        self.assertEqual([m["classic_projection"]["gain"] for m in fits],[.25,-.25])
        data,summaries=fixture()
        saved=deepcopy(data)
        fit_classic(data,list(data),summaries)
        self.assertEqual(saved,data)

    def test_weak_or_unstable_evidence_keeps_standard_model(self):
        self.assertNotIn("classic_projection",fitted(jitter=True))
        self.assertNotIn("classic_projection",fitted(count=6))
        anchors,groups=fixture()
        groups[2]=None
        self.assertNotIn("classic_projection",fit_classic(anchors,list(anchors),groups))
        self.assertIsNone(classic_anchor([]))

    def test_orientation_and_feature_contract(self):
        for size in ((640,480),(480,640)):
            m=fitted(size=size)
            f=fixture(size=size)[0][TARGETS[2]]
            r=dict(valid=True,kind="classic_pupil",frame_size_px=size,features=f)
            before=deepcopy(r)
            actual=predict(m,r)
            self.assertEqual(before,r)
            self.assertIsNotNone(actual)
            saved=json.loads(json.dumps(m))
            self.assertEqual(predict(saved,r),actual)
            projected=f[:]
            projected[1]+=.25*(f[2]*size[0]/size[1]-f[3])
            del saved["classic_projection"]
            np.testing.assert_allclose(actual,predict(saved,dict(r,features=projected)))
            for changes in [dict(valid=False),dict(kind="ritnet_pupil"),
                            dict(frame_size_px=size[::-1]),dict(features=None)]:
                self.assertIsNone(predict(m,dict(r,**changes)))

    def test_profiles_reject_invalid_selection_evidence(self):
        profile=json.loads(json.dumps(route(lambda m,k:False).profile()))
        profile["gaze_contract"]=CLASSIC_CONTRACT
        profile["models"]["eye1"]=fitted()
        self.assertTrue(vr_profile_ok(profile))
        for changes in (dict(gain=.8),dict(size=[480,480]),dict(folds=3),
                        dict(jitter_px=[.3,.8]),dict(rms_deg=[[1.,1.],[2.,.2]]),
                        dict(worst_deg=[[2.,2.],[4.,3.]])):
            trial=deepcopy(profile)
            trial["models"]["eye1"]["classic_projection"].update(changes)
            self.assertFalse(vr_profile_ok(trial))

    def test_two_probe_margin_cannot_reverse_sign_or_increase_bias(self):
        m=fitted()
        center=dict(delta_y=-.19,observed_y=.19,requested_y=0.,spread_deg=1.,spread_y=.04,n=16)
        up=dict(delta_y=-.12,observed_y=-.38,requested_y=-.50,spread_deg=.3,spread_y=.01,n=16)
        def alignment(c):
            return vertical_consensus(m,dict(center=c,up=up),classic=True)[1]["delta_y"]
        self.assertAlmostEqual(alignment(center),-.1125)
        self.assertAlmostEqual(alignment(dict(center,spread_y=.005)),-.12)
        self.assertAlmostEqual(alignment(dict(center,spread_y=1.)),0.)
        old=dict(m)
        old.pop("classic_projection")
        self.assertAlmostEqual(vertical_consensus(old,dict(center=center,up=up),classic=True)[1]["delta_y"],-.12)

    def test_live_and_offline_calibration_agree_without_lookahead(self):
        m=VRCalibration(classic=True)
        m.flex=True
        for pt in TARGETS:
            for k,sign in (("eye1",1),("eye2",-1)):
                f=fixture(sign=sign)[0][pt]
                m.rows[k]=[dict(valid=True,q=.8,kind="classic_pupil",frame_size_px=(640,480),
                                label=pt,features=f,id=i,t=i*.04) for i in range(9)]
            self.assertTrue(m.finish())
            m.restart_step()
        self.assertEqual(m.models["eye1"],fitted(sign=1))
        self.assertEqual(m.models["eye2"],fitted(sign=-1))
        self.assertIsNone(m.profile())

