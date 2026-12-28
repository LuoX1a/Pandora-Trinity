"""Launch only the no-XR player. Transport/clip test, not a headset test."""
import os
import json
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["PANDORA_VR_LINK_CHECK"]="1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QCoreApplication,QTimer
from pandora.trinity.vr_session import VRObservatory, Trial

def main():
    app=QCoreApplication([])
    with tempfile.TemporaryDirectory() as d:
        os.environ["PANDORA_VR_LOG_DIR"]=d
        vr=VRObservatory(lambda:{},lambda:None,lambda *_:False,app)
        trial_tick=Trial.tick
        ack=[]
        signals=[]
        def tick(trial,f,now):
            signals.append(f.get("actionReady"))
            if not trial.sound_id:
                trial.tone("ok","link_check",now)
            if f.get("audioAck") and f["audioAck"] not in ack:
                ack.append(f["audioAck"])
            if ack==[1] and now-trial.sound_time>.53:
                trial.tone("retry","link_check",now)
            if ack==[1,2] and now-trial.sound_time>.62:
                f=dict(f,command="cancel")
            return trial_tick(trial,f,now)
        vr.exited.connect(lambda msg:app.quit())
        with patch.object(Trial,"tick",tick):
            QTimer.singleShot(0,vr.begin)
            QTimer.singleShot(75000,app.quit)
            app.exec()
        if vr.session: vr.stop()
        log=Path(d)/"Unity.log"
        lines=log.read_text("utf8",errors="replace").splitlines() if log.exists() else []
        result=dict(no_xr=True,ack=ack,white_frames=len(signals),log=[s for s in lines if "audio assets" in s or
                      s.startswith("Audio ") or "Exception:" in s][:15])
        print(json.dumps(result))
        assert signals and all(value is False for value in signals),result
        assert ack==[1,2] and any("17280 / 25920" in s for s in lines),result

if __name__=="__main__":
    main()

