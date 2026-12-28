import unittest
from unittest.mock import Mock
from test_trinity_vr import frame, reading
from pandora.trinity.vr_preflight import EyeGate
from pandora.trinity.vr_session import Trial


def eye(t,g=1):
    return dict(reading("eye1",t,(0,0),.12),source_generation=g,capture_generation=g,
                capture_t=t,capture_id=round(t*1000),inference_id=round(t*1000))

class PreflightTests(unittest.TestCase):
    def test_separate_channels_and_blink_hysteresis(self):
        eyes={}
        s=Trial(lambda:eyes,lambda:("walnut",1,1),Mock())
        for i in range(190):
            t=10+i*.04
            eyes["eye2"]=eye(t)
            if i>=12: eyes["eye1"]=eye(t)
            if i in range(40,44): eyes["eye2"]["ocular_geometry"]=None
            s.tick(frame(t,s.seq),t+.001)
            if i==10:
                self.assertTrue(s.eye_status["eye2"]["stable"])
                self.assertFalse(s.eye_status["eye1"]["camera"])
            if i==42:
                self.assertTrue(s.eye_status["eye2"]["stable"])
                self.assertTrue(s.eye_status["eye2"]["gaze"])
                self.assertFalse(s.eye_status["eye2"]["lid"])
        self.assertEqual(s.mode,"exercise")
        before=s.seq
        s.tick(dict(frame(t+.04,s.seq),controllers=False),t+.041)
        self.assertEqual(s.seq,before)
        self.assertFalse(s.problem)

    def test_stale_generation_order_and_separate_camera_age(self):
        gate=EyeGate()
        out=gate.observe(eye(8),8.01,None)[0]
        self.assertTrue(out["gaze"])
        for updates,reason in ((dict(capture_generation=2),"otra generación"),
                (dict(capture_t=9.5),"antigua")):
            report,obs,_=gate.observe(dict(eye(9),**updates),9.5,None)
            self.assertIsNone(obs)
            self.assertIn(reason,report["reason"])
        gate.observe(eye(11),11.01,None)
        report,obs,_=gate.observe(eye(10.96),11.02,None)
        self.assertIsNone(obs)
        self.assertIn("fuera de orden",report["reason"])
        self.assertEqual(len(gate.history),1)

    def test_occluded_lid_requires_recent_open_and_anchor(self):
        gate=EyeGate()
        base=dict(open=.12,center=[.5,.5],width=.45)
        def shut(t):
            s=eye(t)
            s["ocular_geometry"].update(fractions=(1.,0.,0.),opening=.025,gaze_features=None)
            return s
        self.assertIsNone(gate.observe(shut(10),10,base)[1])
        gate.observe(eye(10.1),10.1,base)
        report,m,_=gate.observe(shut(10.2),10.2,base)
        self.assertTrue(report["lid"])
        self.assertFalse(report["gaze"])
        self.assertIsNone(m["ocular_geometry"]["gaze_features"])
        s=shut(10.3)
        s["ocular_geometry"]["surface_center"]=(0.,0.)
        self.assertIsNone(gate.observe(s,10.3,base)[1])
        self.assertIsNone(gate.observe(shut(12),12,base)[1])
        self.assertIsNone(gate.observe(dict(eye(12.1),ocular_geometry=None),12.1,base)[1])

    def test_raw_present_but_clipped(self):
        gate=EyeGate()
        s=eye(10)
        s["ocular_geometry"]["clipped"]=True
        report,m,_=gate.observe(s,10,None)
        self.assertTrue(report["mask"] and report["recent"] and report["anatomy"])
        self.assertFalse(report["gaze"])
        self.assertIn("borde",report["reason"])
        self.assertIsNone(m)

    def test_visible_pupil_during_contraction_is_lid_only(self):
        gate=EyeGate()
        base=dict(open=.12,center=[.5,.5],width=.45)
        gate.observe(eye(9),9,base)
        s=eye(9.04)
        s['ocular_geometry']['opening']=.055
        report,measurement,_=gate.observe(s,9.04,base)
        self.assertTrue(report['lid'] and report['pupil'])
        self.assertFalse(report['gaze'])
        self.assertIsNone(measurement['ocular_geometry']['gaze_features'])

    def test_one_camera_returns_without_restarting_trinity(self):
        eyes={}
        trial=Trial(lambda:eyes,lambda:('device',1,1),Mock())
        for i in range(380):
            t=10+i*.04
            eyes['eye1']=eye(t)
            if i<126 or i>243: eyes['eye2']=eye(t)
            trial.tick(dict(frame(t,trial.seq),audioAck=trial.sound_id),t+.001)
            if i==180:
                self.assertEqual(trial.mode,'exercise')
                self.assertFalse(trial.eye_status['eye2']['gaze'])
        self.assertEqual(trial.exercise.name,'AUDIO_RETRY')
        self.assertIsNone(trial.candidate)

