import json
import unittest
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.ocular_features import raw_eye_features
from pandora.trinity.ocular_calibration import CAMERAS, Calibration, compact, usable_profile
from pandora.trinity.ocular_runtime import OcularRuntime, ocular_snapshot


def observation(k, t, target=(0.,0.), opening=.12):
    x,y = target
    direction = -1 if k == "eye1" else 1
    px,py = .5+.14*x*direction, .46+.1*y
    vector = [px,py,px+.008,py+.005,-.008,-.005,.11,.33,.3,.51,.04,.8]
    return dict(t=t,id=round(1000*t),center=(.5,.5),width=.45,opening=opening,
                features=vector if opening > .06 else None,q=.8 if opening > .06 else 0.,
                valid=opening > .06,state="valid" if opening > .06 else "lost")


def fill(session, start, cameras=CAMERAS):
    step = session.step
    for i in range(40):
        for k in cameras:
            t = start+.76+i*.03+(.003 if k=="eye2" else 0.)
            opening = .12
            wink_camera = "eye1" if step.side == "right" else "eye2"
            if step.kind in ("wink","check_wink") and k==wink_camera or step.kind in ("blink","check_blink"):
                if 8 <= i <= 15:
                    opening = [.081,.054,.027,.018,.018,.022,.044,.07][i-8]
            if step.kind == "partial" and 8 <= i <= 20:
                opening = .072
            row = observation(k,t,step.target,opening)
            session.add(k,row,start,t+.004)
    return session.finish()


class CalibrationTests(unittest.TestCase):
    def test_complete_swapped_mount_roundtrip_and_runtime(self):
        c = Calibration()
        for i in range(40):
            step = c.step
            self.assertTrue(fill(c, 10+i*8), (step,c.problem))
            if c.complete:
                break
        profile = json.loads(json.dumps(c.profile()))
        self.assertTrue(usable_profile(profile))
        self.assertEqual(profile["mapping"], {"left":"eye2","right":"eye1"})
        self.assertIn("0.65", profile["perceptual_depth"])
        run = OcularRuntime()
        samples = {k:observation(k,400,(.34,-.27)) for k in CAMERAS}
        out = run.update(profile,samples,400.06)
        np.testing.assert_allclose(out["gaze"],(.34,-.27),atol=.09)
        self.assertIsNone(run.update(profile,samples,410))
        samples["eye2"]=observation("eye2",400.13)
        self.assertIsNone(run.update(profile,samples,400.15))
        profile["models"]["eye1"]["weights"]=[]
        self.assertFalse(usable_profile(profile))

    def test_single_camera_retry_and_no_duplicate_or_late_samples(self):
        c=Calibration()
        self.assertFalse(fill(c,1,("eye1",)))
        self.assertEqual(c.pending,{"eye2"})
        saved=c.baseline["eye1"].copy()
        c.restart_step()
        r=observation("eye2",4.1)
        c.add("eye2",r,4.,4.11)
        c.add("eye2",r,3.,4.9)
        self.assertFalse(c.rows["eye2"])
        r=observation("eye2",4.8)
        c.add("eye2",r,4.,4.81)
        c.add("eye2",r,4.,4.82)
        self.assertEqual(len(c.rows["eye2"]),1)
        self.assertTrue(fill(c,6,("eye2",)))
        self.assertEqual(c.baseline["eye1"],saved)

    def test_bilateral_closure_cannot_identify_left_camera(self):
        c=Calibration()
        self.assertTrue(fill(c,1))
        for i in range(30):
            t=8+.72+i*.035
            for k in CAMERAS:
                c.add(k,observation(k,t,opening=.022 if 7<i<15 else .12),8,t)
        self.assertFalse(c.finish())
        self.assertFalse(c.mapping)
        self.assertIsNone(c.profile())

    def test_unknown_is_not_closed(self):
        self.assertIsNone(compact(dict(observed_monotonic=1,ocular_geometry=None)))
        mask=np.zeros((80,120),np.uint8)
        self.assertIsNone(raw_eye_features(mask,{}))
        cv2.ellipse(mask,(62,40),(31,16),0,0,360,1,-1)
        cv2.circle(mask,(62,40),13,2,-1)
        cv2.circle(mask,(62,40),7,3,-1)
        cv2.circle(mask,(5,6),4,2,-1)
        features=raw_eye_features(mask,dict(pupil_candidate_frame=(62.,40.),pupil_circularity=.82))
        self.assertEqual(len(features["gaze_features"]),12)
        self.assertEqual(len(features["iris_edge"]),5)
        self.assertAlmostEqual(features["iris_center"][0],62/120,places=3)

    def test_rotation_shared_before_inference_and_preview(self):
        from pandora_legacy_v4_1_1 import MouthMJPEGWorker
        reader=MouthMJPEGWorker()
        reader.set_source("source","url")
        frame=np.arange(24,dtype=np.uint8).reshape(4,6)
        submitted=[]
        reader.frame_sink=lambda frame,*args: submitted.append(frame)
        for turns,degrees in enumerate((0,90,180,270)):
            reader.set_eye_rotation(degrees)
            reader._publish_frame(frame,reader._source)
            preview=reader.take_latest_frame()
            self.assertIs(submitted[-1],preview)
            np.testing.assert_array_equal(preview,np.rot90(frame,-turns))
        generation=reader.source_generation
        reader.set_eye_rotation(0)
        self.assertGreater(reader.source_generation,generation)
        self.assertIsNone(reader.take_latest_frame())

    def test_holdouts_repair_only_failed_camera(self):
        c=Calibration()
        while c.step.kind != "check":
            self.assertTrue(fill(c,1+c.index*5))
        # Only the eye with an intentionally wrong calibration needs refitting.
        c.models["eye2"]["bias"]=[.8,.8]
        self.assertTrue(fill(c,90))
        self.assertEqual(c.step.side,"eye2")
        self.assertEqual(c.pending,{"eye2"})
        self.assertIn(str((.08,-.09)), c.checked["eye1"])

    def test_sender_suppresses_direct_and_derived_gaze_on_loss(self):
        from pandora_legacy_v4_1_1 import PandoraOscSender
        sender=PandoraOscSender()
        sender.enabled=True
        sender.client=Mock()
        sender.addresses.update(active="/active",left_x="/lx",left_lid="/lid",combined_lid="")
        sender.split_routes=[dict(source_key="left_x",positive="/pos",negative="/neg")]
        sender.derived_routes=[dict(source_key="left_x",address="/alias")]
        for observation, lid_expected in ((None,False), (dict(gaze=None,eyes={
               s:dict(gaze=None,openness=.15) for s in ("left","right")}),True)):
            sender.client.reset_mock()
            snapshot,keys=ocular_snapshot(observation)
            self.assertTrue(sender.send_tracking(False,0,0,0,0,snapshot["left_closure"],snapshot["right_closure"],
                    mouth_tracking={"provider_mode":"paused"}, ocular_keys=keys))
            routes={call.args[0] for call in sender.client.send_message.call_args_list}
            self.assertIn("/active",routes)
            self.assertFalse(routes & {"/lx","/pos","/neg","/alias"})
            self.assertEqual("/lid" in routes,lid_expected)

