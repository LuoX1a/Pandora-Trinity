"""Transport fixtures only. Does not open hardware, generate profiles or save video."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from tools import quest_take as q
from test_trinity_vr import frame
from threading import Event

class PixelSource:
    """Paired simulated counts for the recording protocol. Never a physical profile."""
    error=None
    def __init__(self,client,static=False):
        self.client=client
        self.active=Event()
        self.static=static
        self.seq=0
        self.i=0
    def read(self):
        s=self.client.seq
        if s!=self.seq:self.i=0;self.seq=s
        self.i+=1
        i=self.i
        rows={}
        for k in q.EYES:
            area=10000
            if not self.static:
                if s==3:area=max(1000,10000-max(0,i-8)*500)
                if s==5 and i>10:area=5500
                if s==6 and i in (10,11,24,25):area=1500
                if ((s==7 and k=="eye1") or (s==9 and k=="eye2")) and i>9:area=1200
            rows[k]=dict(area=area,pupil=area//5,iris=area//5,sclera=area-2*(area//5),
                         generation=1,id=i+1000*s,t=self.client.now)
        return rows

class Client:
    seq=0
    now=1000.
    sound=0
    def __init__(self,eyes,cancel=0):
        self.eyes=eyes
        self.cancel=cancel
    def makefile(self,*args):return self
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def readline(self,*args):
        self.now+=.04
        for e in self.eyes:e.latest=self.now;e.size=[640,480]
        f=frame(self.now,self.seq)
        f.update(token="temporary_test_token",type="frame",rendered=True,xrState=5,
                 frontOrigin=f["head"],frontRotation=f["rotation"],frontRevision=1,anchored=True,
                 orbVisible=True,audioAck=self.sound)
        if self.cancel and self.seq==self.cancel:f["command"]="cancel"
        return json.dumps(f).encode()
    def sendall(self,line):
        cue=json.loads(line)
        self.seq=cue["seq"]
        if cue["soundId"]!=self.sound:self.tones.append((self.seq,cue["sound"]))
        self.sound=cue["soundId"]

class TakeTests(TestCase):
    def play(self,cancel=0,pixels=None):
        meta=dict(plan=q.plan(),sent=[])
        with TemporaryDirectory() as d:
            eyes=[q.Eye(k,"192.168.1.22",Path(d)) for k in q.EYES]
            c=Client(eyes,cancel)
            c.tones=[]
            with patch.object(q,"CLOCK",lambda:c.now):
                outcome=q.session(c,"temporary_test_token",eyes,Path(d),meta,pixels(c) if pixels else None)
            text=(Path(d)/"xr.jsonl").read_text()
            self.assertNotIn("temporary_test_token",text)
            self.assertFalse(any(e.gate.is_set() for e in eyes))
            self.assertTrue(all(meta["plan"][r["seq"]-1][0]==r["stage"] for r in map(json.loads,text.splitlines())))
        return outcome,c,meta

    def test_recording_cannot_bypass_missing_pixel_source(self):
        result,c,meta=self.play()
        self.assertEqual((result,c.sound),("no_pixel_source",0))
        self.assertEqual(meta["sent"][-1]["key"],"RELAX")
        self.assertNotIn("COMPLETE",str(meta))

    def test_cancel_and_no_mouth(self):
        self.assertEqual(self.play(2)[0],"cancel")
        with self.assertRaises(ValueError):q.Eye("mouth","192.168.1.22",Path("."))
        with self.assertRaises(ValueError):q.checked_host("8.8.8.8")

    def test_no_gesture_retry_never_chimes_ok(self):
        result,c,meta=self.play(pixels=lambda c:PixelSource(c,True))
        self.assertEqual(result,"pixel_evidence_missing")
        self.assertEqual([s for _,s in c.tones],["retry","retry"])
        self.assertNotIn("REOPEN",[r["key"] for r in meta["sent"]])
        self.assertEqual(meta["pixel_events"][-1]["result"],"retry")

    def test_full_recording_with_measured_gestures(self):
        result,c,meta=self.play(pixels=PixelSource)
        self.assertEqual(result,"recorded")
        self.assertEqual(c.tones,[(4,"ok"),(8,"ok"),(10,"ok")])
        self.assertEqual(meta["pixel_events"][1]["evidence"]["eye1"]["paired_frames"],14)
        self.assertEqual(len(meta["sent"]),len(meta["plan"]))
        self.assertNotIn("COMPLETE",str(meta))

