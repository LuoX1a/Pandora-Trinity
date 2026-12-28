"""R11 regressions. No device, user settings or live OSC endpoint required."""
import gc
import math
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import weakref

from pandora.trinity.vrchat_eyes import native_eyes, CENTER, CLOSURE
from pandora.trinity.ocular_runtime import ocular_snapshot
from pandora.trinity.trinity_text import TEXT


def observation(point=None, left=1., right=1., skew=0.01):
    return dict(gaze=point, lid_times={"eye1":4., "eye2":4.+skew},
                eyes=dict(left=dict(camera="eye2", gaze=point, openness=left),
                          right=dict(camera="eye1", gaze=point, openness=right)))


def native(obs):
    return native_eyes(obs, ocular_snapshot(obs)[1])


class EyeRoutes(unittest.TestCase):
    def test_real_coordinate_convention(self):
        for x,y in ((.3,.6),(-.5,-.4),(0.,0.)):
            v=native(observation([x,y]))[CENTER]
            self.assertAlmostEqual(math.hypot(*v),1.)
            self.assertGreater(v[2],0.)
            self.assertAlmostEqual(v[0]/v[2],.45*x)
            self.assertAlmostEqual(v[1]/v[2],-.32*y)

    def test_no_stale_or_invalid_gaze(self):
        self.assertEqual(native(None),{})
        self.assertEqual(native_eyes(observation([.4,.1]),set()),{})
        self.assertNotIn(CENTER,native(observation([math.nan,0.])))
        self.assertNotIn(CENTER,native(observation(None,0.,0.)))

    def test_blink_wink_and_independent_signal_loss(self):
        self.assertEqual(native(observation(None,0.,0.)),{CLOSURE:1.})
        self.assertEqual(native(observation(None,1.,0.)),{CLOSURE:0.})
        self.assertAlmostEqual(native(observation(None,.4,.2))[CLOSURE],.6)
        self.assertEqual(set(native(observation([.5,0],None,1.))),{CENTER})
        self.assertNotIn(CLOSURE,native(observation(None,0.,0.,1.)))
        self.assertNotIn(CLOSURE,native(observation(None,math.nan,.5)))

    def test_avatar_routes_while_blinking_and_paused(self):
        from pandora_legacy_v4_1_1 import PandoraOscSender
        sender=PandoraOscSender()
        sender.client=Mock()
        sender.enabled=True
        paths=["/avatar/parameters/custom/v2/"+k for k in ("EyeLidLeft","EyeLidRight","EyeX")]
        rules=[dict(address=a,source_key=k,transform="eyelid_openness" if i<2 else "identity")
               for i,(a,k) in enumerate(zip(paths,("left_closure","right_closure","combined_x")))]
        sender.configure_addresses({"active":"/active"},adapter_rules={"derived_routes":rules})
        def frame(obs):
            sender.client.reset_mock()
            v,keys=ocular_snapshot(obs)
            self.assertTrue(sender.send_tracking(v["active"],v["left_x"],v["left_y"],
                v["right_x"],v["right_y"],v["left_closure"],v["right_closure"],
                mouth_tracking={"provider_mode":"paused"},ocular_keys=keys,native=native(obs)))
            return dict(c.args for c in sender.client.send_message.call_args_list)
        shut=frame(observation(None,0.,0.))
        self.assertTrue(shut["/active"])
        self.assertEqual(shut[paths[0]],0.)
        self.assertNotIn(paths[2],shut)
        wink=frame(observation([.5,0.],0.,1.))
        self.assertEqual([wink[p] for p in paths],[0.,.75,.5])
        self.assertEqual(wink[CLOSURE],0.)
        self.assertNotIn(paths[0],frame(observation(None,None,1.)))
        self.assertEqual(frame(None),{"/active":False})


class Integration(unittest.TestCase):
    def test_warm_start_requires_unchanged_successful_probe(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tools import shared_runtime as launcher
        with TemporaryDirectory() as tmp, patch.object(launcher,"run") as run, \
             patch.object(launcher,"engine_signature") as fingerprint, patch("builtins.print"):
            stamp=Path(tmp)/"probe"
            fingerprint.return_value=(stamp,"version1")
            run.return_value=0
            self.assertEqual(launcher.check_engines("python"),0)
            self.assertEqual(launcher.check_engines("python"),0)
            self.assertEqual(run.call_count,1)
            fingerprint.return_value=(stamp,"version2")
            self.assertEqual(launcher.check_engines("python"),0)
            self.assertEqual(run.call_count,2)
            run.return_value=3
            self.assertEqual(launcher.check_engines("python",force=True),3)
            self.assertEqual(launcher.check_engines("python"),3)
            self.assertEqual(run.call_count,4)

    def test_opt_in_is_scoped_and_calibration_blocks_delivery(self):
        from pandora_legacy_v4_1_1 import PandoraApp
        obj=SimpleNamespace(ocular_key=lambda:"A",ocular_profiles={"A":{"models":{"eye1":{}}}},
            ocular_osc_profiles=set(),observatory=SimpleNamespace(session=None,checkpoint=None),
            _sync_ocular_osc=Mock(),mark_state_dirty=Mock(),ocular_session_identity=lambda:("A",1),
            _ocular_identity=("A",1))
        obj._active_profile=obj.ocular_profiles.get
        PandoraApp._choose_ocular_osc(obj,True)
        self.assertEqual(obj.ocular_osc_profiles,{"A"})
        obj.observatory.session=object()
        self.assertIsNone(PandoraApp.current_ocular_output(obj))
        obj._sync_ocular_osc.assert_called_with(None)
        obj.observatory.session=None
        obj.observatory.checkpoint=object()
        self.assertIsNone(PandoraApp.current_ocular_output(obj))
        obj.observatory.checkpoint=None
        PandoraApp._choose_ocular_osc(obj,False)
        self.assertFalse(obj.ocular_osc_profiles)
        obj.ocular_profiles.clear()
        obj.ocular_profiles["A"]={"models":{}}
        PandoraApp._choose_ocular_osc(obj,True)
        self.assertFalse(obj.ocular_osc_profiles)
        obj.ocular_profiles.clear()
        PandoraApp._choose_ocular_osc(obj,True)
        self.assertFalse(obj.ocular_osc_profiles)
        self.assertIsNone(PandoraApp.current_ocular_output(obj))

    def test_guide_routes_and_language_coverage(self):
        from pandora_legacy_v4_1_1 import PandoraOnboardingGuide as Guide
        self.assertEqual(set(TEXT),{"en","es","ja","zh","de"})
        for table in TEXT.values():
            self.assertEqual(set(table),set(TEXT["es"]))
            self.assertTrue(all(table.values()))
        self.assertEqual(Guide.TRINITY_STEPS,("connect","calibration","mouth","osc"))
        self.assertIn("wifi",Guide.IVY_STEPS)
        app=Mock()
        for step,tab,sub in (("connect",1,None),("calibration",2,0),("mouth",2,1),("osc",5,None)):
            guide=SimpleNamespace(step=step,pandora_app=app,steps=Guide.TRINITY_STEPS,
                                  TRINITY_STEPS=Guide.TRINITY_STEPS,_refresh=Mock())
            Guide._enter_step(guide)
            app.tabs.setCurrentIndex.assert_called_with(tab)
            if sub is not None:
                app.tracking_sections.setCurrentIndex.assert_called_with(sub)

    def test_session_shared_and_released(self):
        from pandora.trinity import ritnet_qt_worker as worker
        class Engine:
            pass
        with patch.object(worker,"_shared_ref",None),patch.object(worker,"RITNetONNXEngine",Engine):
            a,b=worker.shared_engine(),worker.shared_engine()
            self.assertIs(a,b)
            ref=weakref.ref(a)
            del a
            self.assertIs(ref(),b)
            del b
            gc.collect()
            self.assertIsNone(ref())

