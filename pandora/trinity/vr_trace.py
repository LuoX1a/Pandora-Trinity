"""Bounded local trace. The writer owns the file and never blocks the Qt socket."""
import json
import os
import queue
import threading
import time
import uuid
from logging import LogRecord
from logging.handlers import RotatingFileHandler
from pathlib import Path


class SessionTrace:
    def __init__(self):
        self.directory = Path(os.getenv("PANDORA_VR_LOG_DIR") or
                              Path(os.getenv("LOCALAPPDATA") or Path.home())/"PandorasWave"/"observatorio")
        self.directory.mkdir(parents=True,exist_ok=True)
        self.session = uuid.uuid4().hex[:12]
        self.events = queue.Queue(maxsize=1024)
        self.dropped = 0
        self.closed = threading.Event()
        self.worker = threading.Thread(target=self.write,daemon=True,name="Observatorio trace")
        self.worker.start()

    def event(self, kind, **data):
        try:
            item = dict(event=kind, session=self.session, event_t=time.perf_counter(), **data)
            if self.dropped: item["dropped"]=self.dropped
            self.events.put_nowait(item)
            self.dropped=0
        except queue.Full:
            self.dropped+=1

    def write(self):
        handler=RotatingFileHandler(self.directory/"estados.jsonl",maxBytes=5*1024*1024,
                                    backupCount=2,encoding="utf8")
        try:
            while not self.closed.is_set() or not self.events.empty():
                try: item=self.events.get(timeout=.2)
                except queue.Empty: continue
                line=json.dumps(item,ensure_ascii=False,separators=(",",":"),allow_nan=False)
                handler.emit(LogRecord("vr",20,"",0,line,(),None))
        finally:
            handler.close()

    def close(self):
        self.closed.set()
        self.worker.join(.35)

