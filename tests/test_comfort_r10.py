"""R10 presentation, automatic turn evidence and passive eyelid checks."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_jailbreak import fixture, obs, refs
from test_trinity_vr import frame, reading
from pandora.trinity import CLASSIC_CONTRACT
from pandora.trinity.classic_auto import AutoEye
from pandora.trinity.eye_dynamics import PersonalRuntime
from pandora.trinity.vr_session import Trial
from pandora.trinity.vr_words import words
from pandora.ui.trinity_blink_check import BlinkCheck, BlinkCounts, COPY


class Presentation(unittest.TestCase):
    def test_green_requires_open_and_excludes_early_pixels(self):
        raw = {}
        trial = Trial(lambda:raw, lambda:("key",1,1), Mock(), classic=True)
        trial.mode = "exercise"
        trial.exercise = fixture("LEFT")
        self.assertTrue(trial.cue()["waitOpen"])
        def tick(i, green, value):
            t=4+i*.04
            for k,d in (("eye1",350000),("eye2",500000)):
                raw[k]=reading(k,t-.012,(0,0), (value if k=="eye1" else 10000)/d)
            return trial.tick(dict(frame(t,trial.seq),actionReady=green), t+.001)
        for i in range(5):
            cue=tick(i,False,10000)
        self.assertFalse(cue["waitOpen"])
        n=len(trial.exercise.buffer)
        self.assertEqual(n,3)
        tick(5,False,1000)
        self.assertEqual(trial.display_block,"await_green")
        tick(6,True,1000)
        self.assertEqual(trial.display_block,"before_green")
        self.assertEqual(len(trial.exercise.buffer),n)
        tick(7,True,7000)
        self.assertEqual(len(trial.exercise.buffer),n+1)
        self.assertEqual(trial.exercise.buffer[-1]["eye1"]["area"],7000)
        trial.commit.assert_not_called()

    def test_white_target_blocks_even_on_stable_pose(self):
        for mode in ("sweep","step"):
            trial=Trial(lambda:{},lambda:("key",1,1),Mock(),classic=True)
            trial.mode=mode
            for i in range(5):
                t=1+i*.04
                trial.tick(dict(frame(t,trial.seq),actionReady=False),t+.001)
            self.assertEqual(trial.display_block,"await_green")
            self.assertIsNone(trial.stage_start)
            self.assertEqual(trial.sweep.elapsed,0)
            self.assertFalse(trial.poses)

    def test_turns_use_actual_direction(self):
        a=AutoEye()
        a.groups={"FIX_POINT":[1],"TURN_LEFT":[2]}
        a.finish_turn("TURN_LEFT","TURN_RIGHT")
        self.assertNotIn("TURN_LEFT",a.groups)
        a.groups["TURN_LEFT"]=[3]
        a.finish_turn("TURN_LEFT","TURN_LEFT")
        self.assertEqual(a.groups,{"FIX_POINT":[1],"TURN_LEFT":[3],"TURN_RIGHT":[2]})

    def test_short_turns_and_localized_signal(self):
        t=Trial(lambda:{},lambda:None,Mock())
        t.mode="sweep"
        self.assertGreaterEqual(t.cue()["readSeconds"],4)
        t.sweep.name="TURN_UP"
        turning=t.cue()["readSeconds"]
        self.assertLess(turning,3.3)
        t.sweep.name="RETURN_CENTER"
        self.assertTrue(2<=t.cue()["readSeconds"]<turning)
        for locale,green in (("es","verde"),("en","green"),("ja","緑")):
            self.assertIn(green, words(locale)["WAIT_DOT"])

    def test_unity_world_anchor_and_motion_contract(self):
        src=(Path(__file__).resolve().parents[1]/"unity/ObservatorioVR/Assets/ObservatoryVR.cs").read_text("utf8")
        self.assertIn("anchor+axes*new Vector3(0,-.10f,1.5f),axes",src)
        self.assertIn("sweep && anchored && ready && !align",src)
        self.assertIn("!cue.waitOpen",src)
        self.assertIn("actionReady ? ActionColor : Color.white",src)
        self.assertIn("Vector3.SmoothDamp",src)
        self.assertIn("if(progress>=1) return end",src)
        self.assertIn("Vector3.Slerp",src)


class Check(unittest.TestCase):
    def setUp(self):
        self.r=PersonalRuntime()
        self.p=dict(gaze_contract=CLASSIC_CONTRACT,references=refs(),
                    mapping=dict(left="eye2",right="eye1"),models={})
        self.t=1.
        self.stats=BlinkCounts()

    def feed(self,left,right,n=1):
        for i in range(n):
            self.t+=.04
            rows={k:obs(self.t,a) if a is not None else None
                  for k,a in (("eye1",right),("eye2",left))}
            out=self.r.update(self.p,{},rows,self.t)
            self.stats.update(out)
            self.stats.update(out)
        return out

    def test_blink_and_winks_count_once_on_reopening(self):
        self.feed(10000,10000)
        self.feed(1100,1100,3)
        self.assertFalse(self.stats.events)
        self.feed(10000,10000,8)
        for left,right in ((1000,10000),(10000,1000)):
            self.feed(left,right,3)
            self.feed(10000,10000,8)
        self.assertEqual(dict(self.stats.events),dict(blink=1,wink_left=1,wink_right=1))
        self.assertFalse(self.stats.holds)

    def test_long_closure_requires_continuous_pixels_and_reopening(self):
        self.feed(10000,10000)
        self.feed(1000,1000,27)
        self.assertFalse(self.stats.holds)
        self.feed(10000,10000,6)
        self.assertEqual(dict(self.stats.holds),dict(left=1,right=1))
        self.assertFalse(self.stats.events)
        self.feed(1000,1000,27)
        self.feed(None,1000)
        self.feed(10000,10000)
        self.assertEqual(dict(self.stats.holds),dict(left=1,right=2))

    def test_empty_or_frozen_camera_is_not_a_long_closure(self):
        self.feed(10000,10000)
        self.feed(0,0,26)
        self.feed(10000,10000)
        self.feed(1000,1000)
        self.t+=1
        self.feed(10000,10000)
        self.assertFalse(self.stats.events)
        self.assertFalse(self.stats.holds)

    def test_inline_test_toggle_and_identity(self):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication,QPushButton
        from pandora_legacy_v4_1_1 import PandoraApp
        app=QApplication.instance() or QApplication([])
        b=BlinkCheck()
        button=QPushButton()
        w=SimpleNamespace(camera_system="trinity",current_language="es",guided_active=False,
                          recenter_button=button,blink_check=b,_has_any_eye_calibration=lambda:True)
        w._configure_blink_test=PandoraApp._configure_blink_test.__get__(w)
        button.clicked.connect(PandoraApp.show_eye_tracking_test.__get__(w))
        w._configure_blink_test()
        self.assertTrue(b.isHidden())
        button.click()
        self.assertFalse(b.isHidden())
        for code,copy in COPY.items():
            w.current_language=code
            w._configure_blink_test()
            self.assertEqual(button.text(),copy[1])
        b.observe(self.feed(10000,10000),1)
        b.observe(self.feed(1000,1000,3),1)
        b.observe(self.feed(10000,10000),1)
        self.assertEqual(b.counts.events["blink"],1)
        b.observe(self.feed(None,10000),2)
        self.assertEqual(b.counts.events["blink"],0)
        self.assertFalse(b.bars["left"].isEnabled())
        self.assertEqual(b.bars["right"].value(),100)
        button.click()
        self.assertTrue(b.isHidden())
        b.close()
        button.close()

