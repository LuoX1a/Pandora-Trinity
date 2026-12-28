"""One explicitly requested local acquisition. No calibration, profile or OSC code."""
import argparse, contextlib, http.client, ipaddress, json, math, os, secrets
import shutil, socket, subprocess, sys, threading, time
from pathlib import Path
import cv2
import numpy as np
import psutil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pandora.trinity.vr_words import words
from pandora.trinity.eye_dynamics import Exercises, surface, MAX_AGE
from pandora.trinity.ritnet_inference import RITNetONNXEngine, class_areas
from pandora.trinity.semantic_pupil import geometry, observation

CLOCK=time.perf_counter
EYES=("eye1","eye2")
HELD=("CLOSE_SLOW","LEFT","RIGHT")
MEASURED=set(Exercises.sequence[4:13])
# Seconds only schedule information and the recording's spatial trajectory.
# The eyelid block uses the same paired RAW evidence as the Observatory.
def plan(repeat=False):
    seq=[(k,d,0,0,0) for k,d in [
        ("AUDIO_INTRO",5.),("RELAX",4.),("CLOSE_SLOW",6.),("REOPEN",3.5),
        ("SQUINT",4.),("BLINK",4.5),("LEFT",4.5),("OPEN_ONE",2.5),
        ("RIGHT",4.5),("OPEN_ONE",2.5)]]
    seq.append(("FIX_POINT",6.,0,0,1.5))
    for k in ("TURN_LEFT","TURN_RIGHT","TURN_UP","TURN_DOWN"):
        seconds=(6.5 if k in ("TURN_LEFT","TURN_RIGHT") else 5.5) if repeat else 4.5
        seq.extend([(k,seconds,0,0,1.5),("RETURN_CENTER",4. if repeat else 2.5,0,0,1.5)])
    seq.append(("GAZE",4. if repeat else 3.,0,0,0))
    path=[(0,0,1.5),(-.55,0,1.5),(.55,0,1.5),(0,-.5,1.5),(0,.5,1.5),
                  (-.38,-.35,1.5),(.38,.35,1.5),(.38,-.35,1.5),(-.38,.35,1.5),
                  (0,0,1.5),(0,0,.8),(0,0,3.)]
    if repeat:
        path[2:2]=[(0,0,1.5)]
        path[4:4]=[(0,0,1.5)]
    for x,y,m in path:
        seq.append(("POINT",2. if repeat else 1.45,x,y,m))
    return seq

def dump(v):
    return json.dumps(v,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def checked_host(host):
    address=ipaddress.IPv4Address(host)
    if address.is_loopback or not address.is_private or address.is_unspecified:
        raise ValueError("Walnut LAN IPv4 required")
    return str(address)

class Eye:
    def __init__(self,name,host,folder):
        if name not in EYES:raise ValueError(name)
        self.name,self.host,self.folder=name,checked_host(host),folder
        self.frames=self.skipped=self.latest=self.generation=0
        self.error=None
        self.stop=threading.Event()
        self.gate=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.size=None
        self.packet=None

    def packets(self):
        with contextlib.closing(http.client.HTTPConnection(self.host,80,timeout=2)) as conn:
            conn.request('GET',f"/api/v1/public/streams/{self.name}.mjpeg")
            with conn.getresponse() as r:
                if r.status!=200:raise OSError(str(r.status))
                buf=bytearray()
                while not self.stop.is_set():
                    data=r.read1(8192)
                    t=CLOCK()
                    if not data:raise OSError("stream ended")
                    buf.extend(data)
                    if len(buf)>4000000:raise OSError("MJPEG oversized")
                    if b'\xff\xd9' not in buf[max(0,len(buf)-len(data)-1):]:continue
                    # Preserve all complete images even when TCP coalesces packets.
                    while True:
                        end=buf.find(b'\xff\xd9')
                        if end<0:break
                        start=buf.find(b'\xff\xd8',0,end)
                        if start>=0:yield t,bytes(buf[start:end+2])
                        del buf[:end+2]

    def run(self):
        try:
            with (self.folder/(self.name+'.mjpeg')).open('xb') as video, (self.folder/(self.name+'.jsonl')).open('x',encoding='utf8') as index:
                while not self.stop.is_set():
                    self.generation+=1
                    try:
                        for t,jpeg in self.packets():
                            if self.size is None or self.frames%60==0:
                                img=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_GRAYSCALE)
                                if img is None:
                                    self.skipped+=1
                                    continue
                                if img.shape!=(480,640):raise ValueError("expected 640 x 480")
                                self.size=[640,480]
                            self.latest=t
                            if not self.gate.is_set():continue
                            n=self.frames+1
                            offset=video.tell()
                            video.write(jpeg)
                            index.write(dump(dict(id=n,t=t,generation=self.generation,offset=offset,length=len(jpeg)))+'\n')
                            self.frames=n
                            self.packet=(self.generation,n,t,jpeg)
                            if n%30==0:video.flush();index.flush()
                    except (http.client.HTTPException,TimeoutError,ConnectionError,OSError) as e:
                        if getattr(e,'errno',None) in (28,13):raise
                        self.stop.wait(.2)
        except Exception as e:self.error=repr(e)

def ready(f,eyes,t):
    return (all(t-e.latest<.28 and e.size and not e.error for e in eyes)
        and all(f.get(k) for k in ("stereo","focused","controllers","tracked","audioReady"))
        and f.get("xrState")==5 and 0<=f["uncertainty"]<.018 and -.008<=t-f["t"]<=.12
        and .035<math.dist([f["left"][k] for k in 'xyz'],[f["right"][k] for k in 'xyz'])<.10)

class LivePixels:
    """One warmed ONNX session in the standalone recorder. No waiting in IPC."""
    def __init__(self,eyes,rotations):
        self.eyes=eyes
        self.rotations=rotations
        self.stop=threading.Event()
        self.active=threading.Event()
        self.error=None
        self.rows={}
        self.engine=RITNetONNXEngine()
        self.engine.infer(np.zeros((480,640,3),np.uint8))  # warm-up only
        self.thread=threading.Thread(target=self.run,daemon=True)

    def measure(self,k,packet):
        gen,n,t,jpeg=packet
        image=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_COLOR)
        if image is None or image.shape[:2]!=(480,640):raise ValueError("camera dimensions")
        angle=self.rotations[k]
        if angle:image=cv2.rotate(image,{90:cv2.ROTATE_90_CLOCKWISE,180:cv2.ROTATE_180,270:cv2.ROTATE_90_COUNTERCLOCKWISE}[angle])
        sample=self.engine.infer(image)
        mask=sample["raw_mask"]
        counts=class_areas(mask)
        if counts!=tuple(sample["raw_class_areas"]):raise ValueError("pixel mismatch")
        row=surface(dict(source_generation=gen,frame_id=n,observed_monotonic=t,
                         raw_class_areas_px=counts),self.rows.get(k))
        if row:
            row["semantic_pupil"]=geometry(mask)
            self.rows[k]=row

    def run(self):
        try:
            while not self.stop.is_set():
                if not self.active.wait(.05):continue
                pair=[e.packet for e in self.eyes]
                if not all(pair) or any(self.rows.get(e.name,{}).get("id")==p[1] for e,p in zip(self.eyes,pair)):
                    self.stop.wait(.003)
                    continue
                for e,p in zip(self.eyes,pair):self.measure(e.name,p)
                self.latest=self.rows.copy()
        except Exception as err:
            self.error=repr(err)

    def read(self):
        return getattr(self,"latest",{})


class RecordingExercises:
    def __init__(self):
        self.ex=Exercises()
        self.ex.index=self.ex.sequence.index("RELAX")
        self.visible=None
        self.generation=None

    def feed(self,name,pixels,t,now,dt):
        if name!=self.ex.name:raise ValueError("Unexpected recording sequence")
        if self.visible is None:self.visible=t
        rows={k:pixels.get(k) for k in EYES}
        good={}
        for k,r in rows.items():
            if not r or r["t"]<self.visible or not 0<=now-r["t"]<=MAX_AGE:
                rows[k]=None
                good[k]=False
                continue
            good[k]=observation(r.get("semantic_pupil"),r,self.ex.refs.get(k))["valid"]
        if all(rows.values()):
            gen=tuple(rows[k]["generation"] for k in EYES)
            if self.generation is not None and gen!=self.generation:return "source_changed"
            self.generation=gen
        return self.ex.feed(rows,good,dt)


def session(client,token,eyes,folder,meta,pixels=None):
    script=meta["plan"]
    copy=words("es")
    copy["AUDIO_INTRO"]=copy["WAIT_DOT"]+" "+copy["AUDIO_INTRO"]
    gate=RecordingExercises()
    meta["pixel_events"]=[]
    attempts={}
    stage_start=None
    if meta.get("repeat"):
        copy.update(TURN_LEFT="Gira la cabeza a tu izquierda. Mira el punto.",
                    TURN_RIGHT="Gira la cabeza a tu derecha. Mira el punto.",
                    RETURN_CENTER="Vuelve al centro y espera. Mira el punto.",
                    TURN_UP="Inclina la cabeza hacia arriba. Mira el punto.",
                    TURN_DOWN="Baja la barbilla. Mira el punto.",
                    GAZE="Ahora deja la cabeza quieta. Sigue el punto con los ojos.")
    stage=-1
    sound=0
    sound_kind=""
    elapsed=0.
    last=since=started=missing=None
    deadline=CLOCK()+65
    seq=0
    packet=0
    finish=""
    with client.makefile('rb') as reader,(folder/'xr.jsonl').open('x',encoding='utf8') as record:
        while True:
            line=reader.readline(16384)
            now=CLOCK()
            if not line:
                return finish or "disconnected"
            f=json.loads(line)
            if not secrets.compare_digest(f.pop('token'),token):raise ValueError("unauthenticated IPC")
            if f["type"]=="sync":
                client.sendall((dump(dict(host=now))+"\n").encode())
                continue
            if f["type"]!="frame":raise ValueError("bad IPC")
            packet+=1
            if f.get("command") in ("cancel","xr_failed"):finish=f["command"]
            ok=bool(ready(f,eyes,now))
            if f.get("audioAck")==sound:sound_kind=""
            if not finish:
                if stage<0:
                    if now>deadline:finish="prepare_timeout"
                    if ok:
                        if since is None:since=now
                        if now-since>.55:
                            for e in eyes:e.gate.set()
                            stage=0;started=now;seq=1
                    else:since=None
                else:
                    k,d,*_=script[stage]
                    actual=f["seq"]==seq and f["rendered"]
                    if k not in ("AUDIO_INTRO","GAZE","POINT","RETRY"):
                        actual=actual and f.get("orbVisible") and not f.get("textVisible",True) and f["settled"]
                    dt=0.
                    if actual and ok:
                        if last is not None:dt=min(.09,max(0,f["t"]-last))
                        elapsed+=dt
                        last=f["t"]
                    else:
                        gate.visible=None
                        last=None
                    if not ok:
                        if missing is None:missing=now
                        if k in HELD or now-missing>3.:finish="interrupted"
                    else:missing=None
                    if now-started>sum(s[1] for s in script)+4.5*len(script)+90.:finish="limit"
                    advance=False
                    if not finish and k in MEASURED:
                        if pixels is None or pixels.error:finish="no_pixel_source"
                        else:
                            pixels.active.set()
                            if stage_start is None:stage_start=now
                            status=None
                            if now-stage_start>20.:
                                status=gate.ex.again("safety_timeout")
                            elif actual and ok:
                                status=gate.feed(k,pixels.read(),f["t"],now,dt)
                            if status:
                                event=dict(stage=k,seq=seq,result=status,t=now)
                                if status=="source_changed":finish=status
                                elif status=="next":
                                    advance=True
                                    if k in ("CLOSE_SLOW","REOPEN"):
                                        event["evidence"]=gate.ex.records["closure_pixels"]
                                        event["confirmed"]=k=="REOPEN"
                                    if k in HELD:sound+=1;sound_kind="ok"
                                else:
                                    event["reason"]=gate.ex.events[-1][1]
                                    attempts[k]=attempts.get(k,0)+1
                                    if attempts[k]>1:finish="pixel_evidence_missing"
                                    else:
                                        # A new sequence restarts presentation. A failed
                                        # reopening also invalidates its earlier proposal.
                                        previous={"REOPEN":("RELAX","CLOSE_SLOW"),
                                                  "OPEN_ONE":(gate.ex.name,)}.get(k,())
                                        repeat=[next(s for s in script if s[0]==name)
                                                for name in (*previous,k)]
                                        script[stage+1:stage+1]=[("RETRY",2.5,0,0,0),*repeat]
                                        if k in HELD:sound+=1;sound_kind="retry"
                                        advance=True
                                meta["pixel_events"].append(event)
                    elif not finish:
                        if pixels is not None:pixels.active.clear()
                        advance=elapsed>=d
                    if advance:
                        gate.visible=None
                        stage_start=None
                        if stage+1==len(script):finish="recorded"
                        else:stage+=1;seq+=1;elapsed=0.;last=None
            if stage>=0:
                # Log the stage that was actually rendered, not the next command.
                rendered=f["seq"]-1
                if 0<=rendered<len(script):
                    row={k:f[k] for k in ('seq','t','uncertainty','rotation','head','left','right','target','frontOrigin','frontRotation','frontRevision','anchored','orbVisible','focused','stereo','tracked','settled','stable','angular','linear','rendered','audioAck','xrState')}
                    row.update(stage=script[rendered][0],rx=now,eligible=ok,textVisible=f.get("textVisible",True))
                    record.write(dump(row)+'\n')
            k,d,x,y,m=script[stage] if stage>=0 else ('',0,0,0,0)
            if seq and len(meta['sent'])<seq:
                meta['sent'].append(dict(seq=seq,key=k,t=now))
                record.flush()
                print(seq,k,*[e.frames for e in eyes],flush=True)
            if finish:
                for e in eyes:e.gate.clear()
                if k in HELD and finish!='recorded':
                    sound+=1;sound_kind="retry"
            problem=""
            if not ok:
                problem=copy["WAIT_CONTROLLER" if not f.get("controllers") else "XR_FOCUS" if not f.get("focused") else "WAIT_CAMERA"]
            mode="exit" if finish else "step" if k=="POINT" else "sweep" if m else "exercise"
            guided=bool(k and k not in ("AUDIO_INTRO","GAZE","POINT","RETRY"))
            cue=dict(mode=mode,seq=seq,packet=packet,text=copy.get(k,""),problem=problem,
                     meters=1.5 if guided else m,readSeconds=3.3 if guided else 0.,
                     x=x,y=y,closing=k in HELD,soundId=sound,sound=sound_kind,
                     align=k=="FIX_POINT",alignHelp=copy["ALIGN"],cancel=copy["CANCEL"],
                     cancelTrigger=copy["CANCEL_TRIGGER"],waitLink=copy["WAIT_LINK"])
            client.sendall((dump(cue)+"\n").encode())
            if finish:return finish

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--host',required=True,type=checked_host)
    parser.add_argument('--dest',type=Path,required=True)
    parser.add_argument('--repeat',action='store_true')
    parser.add_argument('--rotate',type=int,nargs=2,required=True,choices=[0,90,180,270])
    opt=parser.parse_args()
    running={p.info['name'].lower() for p in psutil.process_iter(['name']) if p.info['name']}
    if running.intersection({'vrchat.exe','pandoraobservatory.exe'}) or 'vrserver.exe' not in running:
        raise RuntimeError("SteamVR required, no VRChat or other Observatory")
    exe=ROOT/'runtime/observatory_vr/PandoraObservatory.exe'
    folder=opt.dest.resolve()
    if not exe.is_file() or folder.is_relative_to(ROOT):raise ValueError("Use an external, local recording directory")
    folder.mkdir(exist_ok=False,parents=True)
    if shutil.disk_usage(folder).free<1400000000:raise ValueError("Need 1.4 GB free")
    eyes=[Eye(k,opt.host,folder) for k in EYES]
    meta=dict(format="trinity_private_eye_take_v1",plan=plan(opt.repeat),repeat=opt.repeat,sent=[],rotations=dict(zip(EYES,opt.rotate)),
        clock="perf_counter seconds, MJPEG reception on PC, OpenXR pose converted by TrinityLink",
        labels="requested tasks only, not certified gaze or anatomy",validated=False)
    proc=None
    pixels=LivePixels(eyes,meta["rotations"])
    try:
        pixels.thread.start()
        for e in eyes:e.thread.start()
        end=CLOCK()+10.
        while not all(CLOCK()-e.latest<.25 and e.size for e in eyes):
            if CLOCK()>end:raise RuntimeError("camera unavailable")
            time.sleep(.05)
        with socket.socket() as server:
            server.bind(('127.0.0.1',0));server.listen(1);server.settimeout(40.)
            secret=secrets.token_hex(32)
            env=dict(os.environ,PANDORA_VR_PORT=str(server.getsockname()[1]),PANDORA_VR_TOKEN=secret)
            env.pop("PANDORA_VR_LINK_CHECK",None)
            proc=subprocess.Popen([str(exe),'-logFile',str(folder/'Unity.log')],cwd=exe.parent,env=env)
            conn,_=server.accept()
            with conn:
                conn.settimeout(12.)
                conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                meta["outcome"]=session(conn,secret,eyes,folder,meta,pixels)
                # Keep IPC open until the render thread processes the exit cue.
                try:proc.wait(timeout=2.)
                except subprocess.TimeoutExpired:pass
    finally:
        pixels.stop.set()
        if pixels.thread.ident is not None:pixels.thread.join(3.)
        if pixels.error:meta["pixel_error"]=pixels.error
        for e in eyes:e.gate.clear();e.stop.set()
        for e in eyes:e.thread.join(3.)
        if proc:
            try:meta['exit']=proc.wait(8.)
            except subprocess.TimeoutExpired:meta['exit']=None
        meta["eyes"]={e.name:dict(count=e.frames,size=e.size,connections=e.generation,error=e.error,skipped=e.skipped) for e in eyes}
        (folder/"session.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf8')
        print(meta.get("outcome"),meta['eyes'],flush=True)
if __name__=='__main__':main()

