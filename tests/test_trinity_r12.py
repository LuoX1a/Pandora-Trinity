"""Public avatar configuration fixtures. No user files or network required."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from pandora_legacy_v4_1_1 import VRChatOscListener as Reader, PandoraOscSender
from pandora.trinity.vr_session import player_args


def param(name,t="Float",address=None):
    return dict(name=name,input=dict(address=address or "/avatar/parameters/"+name,type=t))


def configure(data,query=None):
    cfg=dict(avatar_id="a",inputs=Reader._legacy_inputs(data),declared={p["name"] for p in data})
    result=Reader._merge_avatar_info(query,cfg,"a")
    sender=PandoraOscSender()
    sender.configure_addresses(result["addresses"],adapter_rules=result["adapter_rules"])
    sender.client=Mock()
    sender.enabled=True
    return sender,result


def frame(sender,left=1.,right=0.,paused=False):
    sender.client.reset_mock()
    mouth=dict(active=True,provider_mode="paused" if paused else "babble",
               unified_expressions=dict(JawOpen=.74,JawRight=.7,JawLeft=.1,MouthSmileLeft=.8,
                    MouthFrownLeft=.3,MouthPucker=.75,CheekPuffRight=.15,CheekSuckRight=.65))
    assert sender.send_tracking(True,.25,.4,.35,.4,left,right,mouth_tracking=mouth)
    return {k.removeprefix("/avatar/parameters/"):v for k,v in
            (c.args for c in sender.client.send_message.call_args_list)}


class AutoRoutes(TestCase):
    def test_prefixed_and_simplified(self):
        s,r=configure([param("FT/v2/"+k) for k in ("EyeX","EyeY","EyeLid","JawX","JawOpen",
            "SmileFrownLeft","CheekPuffSuckRight","LipPucker","PupilDilation")])
        self.assertTrue(r["eye_compatible"] and r["mouth_compatible"])
        d=frame(s)
        for key,num in (("EyeX",.30),("EyeY",.40),("JawX",.60),("SmileFrownLeft",.5),
                        ("CheekPuffSuckRight",-.5),("JawOpen",.74)):
            self.assertAlmostEqual(d["FT/v2/"+key],num)
        self.assertNotIn("FT/v2/PupilDilation",d)
        self.assertNotIn("FT/v2/JawX",frame(s,paused=True))

    def test_blink_is_not_lid_or_toggle(self):
        s,_=configure([param("Blink","Bool"),param("BlinkLock"),param("DisableBlink","Bool"),
                       param("FT/Local/EyeLidSmoother"),param("EyeBlinkLeft"),param("EyeLidRight"),
                       param("EyeTrackingActive","Float"),param("GestureLeft","Int")])
        d=frame(s)
        self.assertEqual(set(d),{"EyeBlinkLeft","EyeLidRight","EyeTrackingActive","Blink"})
        self.assertIs(d["Blink"],False)
        self.assertIs(frame(s,right=1.)["Blink"],True)
        self.assertEqual((d["EyeBlinkLeft"],d["EyeLidRight"]),(1.,.75))
        self.assertIs(type(d["EyeTrackingActive"]),float)

    def test_missing_or_read_only_input(self):
        blocked=set()
        tree={"CONTENTS":{"a":dict(FULL_PATH="/avatar/parameters/EyeX",TYPE="f",ACCESS=1),
                          "b":dict(FULL_PATH="/avatar/parameters/EyeY",TYPE="f",ACCESS=3),
                          "c":dict(FULL_PATH="/avatar/parameters/JawOpen",TYPE="f",ACCESS=2)}}
        inputs=Reader._flatten_oscquery(tree,blocked)
        s,_=configure([param("EyeX"),dict(name="EyeY",output=dict(address="/bad")),
                       param("JawOpen","Float","/custom/jaw")],
                      dict(avatar_id="a",inputs=inputs,read_only=blocked))
        self.assertEqual(frame(s),{"/custom/jaw":.74})

    def test_only_bits_and_sign(self):
        s,_=configure([param("Echo/v2/CheekPuffSuckRight"+k,"Bool") for k in ("1","2","4","Negative")])
        d=frame(s)
        self.assertEqual(len(d),4)
        self.assertTrue(all(type(v) is bool for v in d.values()))
        self.assertTrue(d["Echo/v2/CheekPuffSuckRightNegative"])
        self.assertTrue(d["Echo/v2/CheekPuffSuckRight4"])

    def test_prefer_float_and_ignore_incomplete_bits(self):
        s,_=configure([param("EchoFT/v2/JawOpen")]+[param("Binary/v2/JawOpen"+str(k),"Bool")
                    for k in (1,2,4)]+[param("v2/LipPucker"+str(k),"Bool") for k in (1,4)])
        self.assertEqual(frame(s),{"EchoFT/v2/JawOpen":.74})

    def test_arkit_pairs_with_prefix(self):
        s,_=configure([param("Face/EyeLook"+k) for k in ("InLeft","OutLeft","UpRight","DownRight")])
        self.assertEqual(frame(s),{"Face/EyeLookInLeft":.25,"Face/EyeLookOutLeft":0.,
                                   "Face/EyeLookUpRight":.4,"Face/EyeLookDownRight":0.})

    def test_old_avatar_does_not_leak(self):
        stale=dict(avatar_id="b",inputs=Reader._legacy_inputs([param("Old/JawOpen")]))
        s,r=configure([param("New/EyeY")],stale)
        self.assertEqual(frame(s),{"New/EyeY":.4})
        _,next_r=configure([param("Custom/EyeY")])
        self.assertNotEqual(Reader._resolution_signature(r),Reader._resolution_signature(next_r))
        s.configure_addresses({},adapter_rules={"route_types":{}})
        self.assertFalse(frame(s))

    def test_poll_uses_udp_id_and_discards_inflight_avatar_switch(self):
        for change in (False, True):
            reader = SimpleNamespace(running=True, resolve_generation=1,
                current_oscquery_endpoint="localhost", oscquery_poll_interval=1,
                current_avatar_id="avtr_a", _udp_avatar_id="avtr_a",
                _read_legacy_json=Mock(return_value=None), _resolve_avatar=Mock(),
                _merge_avatar_info=Reader._merge_avatar_info,
                _resolution_signature=Reader._resolution_signature, _last_resolution_signature=None)
            def query(endpoint):
                reader.running=False
                if change:
                    reader.resolve_generation+=1
                return {"avatar_id":"", "inputs":[]}
            reader._query_avatar=query
            with patch("pandora_legacy_v4_1_1.time.sleep"):
                Reader._oscquery_poll_loop(reader)
            if change:
                reader._read_legacy_json.assert_not_called()
                reader._resolve_avatar.assert_not_called()
            else:
                reader._read_legacy_json.assert_called_once_with("avtr_a")
                reader._resolve_avatar.assert_called_once_with("avtr_a",generation=2)

    def test_fullscreen_is_independent_from_diagnostic(self):
        screen=SimpleNamespace(devicePixelRatio=lambda:1.25,
            size=lambda:SimpleNamespace(width=lambda:2048,height=lambda:1152))
        log=Path("Unity.log")
        self.assertEqual(player_args(False,log,screen)[:-2],["-screen-fullscreen","1",
            "-window-mode","borderless","-screen-width","2560","-screen-height","1440"])
        self.assertEqual(player_args(True,log,screen)[:-2],["-batchmode","-nographics"])

