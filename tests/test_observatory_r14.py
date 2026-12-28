"""Protocol-only tests. No real profile, camera, OpenXR session or network."""
from unittest import TestCase
from unittest.mock import Mock
from pandora.trinity.vr_words import words
from pandora.trinity.dot_range import DotRange
from pandora.trinity.eye_dynamics import Exercises,CAMERAS,valid_wink
from pandora.trinity.vr_session import Trial
from test_trinity_vr import frame,reading
from test_jailbreak import drive,refs


class WhiteTarget(TestCase):
    def setUp(self):
        self.data={}
        self.s=Trial(lambda:self.data,lambda:("device",1,1),Mock(),classic=True,compact=True)
        self.s.mode="exercise"
        self.t=10.

    def tick(self,v=10000,missing=False,**flags):
        self.t+=.04
        self.data.clear()
        for k,d in (("eye1",350000),("eye2",500000)):
            if k=="eye2" and missing:continue
            self.data[k]=reading(k,self.t-.014,(0,0),v/d)
        f=dict(frame(self.t,self.s.seq),actionReady=False,targetInView=True,targetDrawn=True)
        f.update(flags)
        return self.s.tick(f,self.t+.001)

    def closure(self):
        self.s.exercise.index=1
        self.s.exercise.refs=refs()

    def test_open_accepted_on_white_no_text_or_count_during_reading(self):
        self.assertEqual(self.s.cue()["text"],"Mira el punto con los ojos abiertos.")
        for _ in range(65):self.tick(42000,textVisible=True)
        self.assertFalse(self.s.exercise.buffer)
        self.assertEqual(self.s.exercise.elapsed,0)
        for _ in range(85):
            out=self.tick(42000,controllers=False,stable=False)
            if self.s.message:break
        self.assertEqual(out["text"],"✓")
        self.assertEqual(self.s.exercise.name,"CLOSE_SLOW")
        self.assertGreaterEqual(self.s.exercise.refs["eye1"]["natural"]["count"],18)
        self.assertFalse(out["closing"])

    def test_first_drop_prompts_then_pauses_second_until_trigger(self):
        for j in range(2):
            seq=self.s.seq
            for _ in range(28):
                out=self.tick(300)
                if self.s.seq!=seq:break
            self.assertEqual(self.s.exercise.name,"RELAX")
            self.assertFalse(self.s.exercise.proposed)
            if j==0:self.assertEqual(out["text"],"Abre los ojos y mira el punto.")
        self.assertTrue(out["retryInput"])
        self.assertEqual(self.s.message,"RETRY_FIT")
        for _ in range(30):self.tick(42000,retrySeq=seq)
        self.assertFalse(self.s.exercise.buffer)
        fresh=self.tick(42000,retrySeq=self.s.seq)
        self.assertFalse(fresh["retryInput"])
        self.assertEqual(self.s.failed_reads,0)
        self.s.commit.assert_not_called()

    def test_held_timeout_begins_on_white_not_while_reading(self):
        self.closure()
        for _ in range(160):self.tick(10000,textVisible=True,orbVisible=False)
        self.assertIsNone(self.s.deadline)
        for _ in range(165):
            out=self.tick(10000)
            if self.s.sound:break
        self.assertEqual(out["sound"],"retry")
        self.assertFalse(self.s.exercise.proposed)
        self.assertEqual(self.s.exercise.name,"CLOSE_SLOW")
        self.assertEqual(self.s.message,"RETRY_CLOSE")

    def test_focus_and_camera_loss_immediately_release_hold(self):
        for failure in (dict(focused=False),dict(missing=True),dict(tracked=False)):
            self.setUp()
            self.closure()
            for _ in range(6):self.tick()
            out=self.tick(**failure)
            self.assertEqual(out["sound"],"retry")
            self.assertFalse(self.s.exercise.proposed)
            self.assertEqual(self.s.attempt["passed"],False)
            self.s.commit.assert_not_called()

    def test_sound_requires_measured_descent_then_reopen(self):
        self.closure()
        for v in [10000]*10+[8600,6400,4100,2800]+[1000]*14:
            out=self.tick(v)
            if self.s.sound:break
        self.assertEqual(self.s.sound,"ok")
        self.assertEqual(out["text"],"")
        self.assertFalse(self.s.attempt["passed"])
        self.assertEqual(self.s.attempt["pixel_evidence"]["eye1"]["paired_frames"],14)
        for _ in range(14):self.tick(10000)
        self.assertEqual(self.s.exercise.name,"REOPEN")
        for _ in range(15):
            out=self.tick(10000,audioAck=self.s.sound_id)
            if self.s.message:break
        self.assertEqual(self.s.activity,"SUCCESS")
        self.assertEqual(self.s.exercise.name,"BLINK")

    def test_r10_readiness_before_white_cue(self):
        self.closure()
        self.assertTrue(self.s.cue()["waitOpen"])
        self.assertEqual(self.s.cue()["meters"],0)
        for _ in range(40):out=self.tick(10000,textVisible=True,orbVisible=False)
        self.assertEqual(self.s.exercise.open_run,0)
        for _ in range(40):out=self.tick(5500,orbVisible=False)
        self.assertTrue(out["waitOpen"])
        self.assertEqual(self.s.failed_reads,0)
        self.assertIsNone(self.s.deadline)
        for _ in range(3):out=self.tick(10000,orbVisible=False)
        self.assertFalse(out["waitOpen"])
        self.assertEqual(out["meters"],1.5)
        self.assertTrue(out["closing"])
        self.assertFalse(self.s.exercise.buffer)
        self.assertIsNone(self.s.deadline)
        self.tick()
        self.assertIsNotNone(self.s.deadline)
        self.s.commit.assert_not_called()

    def test_one_blink_survives_prompt_without_copying_partial_events(self):
        e=self.s.exercise
        e.refs=refs()
        e.index=e.sequence.index("BLINK")
        cycle=[(10000,10000)]*5+[(1600,1500)]*3+[(10000,10000)]*3
        self.assertIsNone(drive(e,cycle))
        e.again("insufficient_evidence")
        self.assertEqual(self.s.cue()["text"],"Parpadea una vez más.")
        self.assertFalse(e.blink_low)
        self.assertEqual(drive(e,cycle),"next")
        self.assertEqual(e.name,"LEFT")

    def test_one_round_for_clear_and_narrowed_peer(self):
        for peer in [10000,6400,5600]:
            e=Exercises(compact=True)
            e.refs=refs()
            e.index=e.first_wink
            clock=0
            def samples(pairs):
                nonlocal clock
                for a,b in pairs:
                    clock+=1
                    rows={k:dict(t=clock*.04,area=x,id=clock,generation=1,
                                 iris=x//4,pupil=600 if x>5000 else 0)
                          for k,x in zip(CAMERAS,(a,b))}
                    result=e.feed(rows,dict.fromkeys(CAMERAS,False),.04)
                    if result:return result
            for name,low in (("LEFT",(1200,peer)),("RIGHT",(peer,1200))):
                self.assertEqual(e.name,name)
                self.assertEqual(samples([(10000,10000)]*5+[low]*20),"next")
                self.assertEqual(e.name,"OPEN_ONE")
                self.assertEqual(samples([(10000,10000)]*11),"next")
            self.assertEqual(e.name,"GAZE")
            self.assertEqual(e.confirmations,[{"left":"eye1","right":"eye2"}])
            self.assertEqual(set(e.single_winks),{"left","right"})
            for side,k in e.confirmations[0].items():
                event=e.single_winks[side]
                self.assertTrue(valid_wink(event,side,k,e.refs))
                self.assertFalse(valid_wink(dict(event,reopened=False),side,k,e.refs))
                if peer==5600:
                    self.assertEqual(event["evidence"],"partial_peer")
                    other="eye2" if k=="eye1" else "eye1"
                    for pair in event["window"]:
                        pair[other].update(iris=0,pupil=0)
                    self.assertFalse(valid_wink(event,side,k,e.refs))

    def test_failed_right_preserves_left(self):
        e=Exercises(compact=True)
        e.refs=refs()
        e.confirmations[0]["left"]="eye1"
        e.index=e.sequence.index("RIGHT")
        self.assertIsNone(drive(e,[(10000,10000)]*5+[(1200,10000)]*14))
        self.assertEqual(e.reason,"inconsistent_side")
        e.again(e.reason)
        self.assertEqual(e.name,"RIGHT")
        self.assertEqual(e.confirmations,[{"left":"eye1"}])
        self.assertIsNone(e.pending)
        self.assertNotIn("right",e.single_winks)

    def test_simultaneous_closure_never_assigns_a_side(self):
        e=Exercises(compact=True)
        e.refs=refs()
        e.index=e.first_wink
        self.assertIsNone(drive(e,[(10000,10000)]*6+[(1100,1150)]*24))
        self.assertEqual(e.name,"LEFT")
        self.assertEqual(e.confirmations,[{}])
        self.assertIsNone(e.pending)

    def test_missing_axis_only(self):
        d=DotRange()
        d.results["eye1"]={"left":{}}
        d.report={"failed":True}
        d.resume_missing()
        self.assertEqual({d.name,*d.todo},{"TURN_UP","TURN_DOWN"})

    def test_audio_interlock(self):
        self.closure()
        for _ in range(16):out=self.tick(audioReady=False,textVisible=True)
        self.assertTrue(out["retryInput"])
        self.assertEqual(out["problem"],words("es")["CHECK_AUDIO"])
        self.tick(textVisible=True)
        self.assertTrue(self.s.check_audio)
        self.tick(retrySeq=self.s.seq,textVisible=True)
        self.assertFalse(self.s.check_audio)
        self.assertIsNone(self.s.deadline)

    def test_locales(self):
        for language in ("es","en","ja","zh","de"):
            copy=words(language)
            direct=" ".join(text for key,text in copy.items() if key.startswith(("SHORT_","RETRY_","OPEN_FIRST")))
            self.assertNotRegex(direct.lower(),r"verde|green|grün|緑|绿|eye[12]")
            self.assertEqual(copy["SUCCESS"],"✓")
            self.assertEqual(copy["SHORT_CLOSE_SLOW"].count("\n"),1)

