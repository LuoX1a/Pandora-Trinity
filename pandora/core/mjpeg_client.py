"""Reusable MJPEG frame reader prepared for Eye and Mouth modules."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable

import cv2
import numpy as np
import requests

FrameCallback = Callable[[np.ndarray, float], None]
ErrorCallback = Callable[[Exception], None]


class MJPEGClient:
    def __init__(
        self,
        url: str,
        on_frame: FrameCallback,
        on_error: ErrorCallback | None = None,
        connect_timeout: float = 3.0,
        read_timeout: float = 5.0,
    ) -> None:
        self.url = url
        self.on_frame = on_frame
        self.on_error = on_error
        self.timeout = (connect_timeout, read_timeout)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._response: requests.Response | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="PandoraMJPEG", daemon=True)
        self._thread.start()

    def stop(self, wait_seconds: float = 1.0) -> None:
        self._stop.set()
        response = self._response
        if response is not None:
            response.close()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=wait_seconds)
        self._thread = None

    def _run(self) -> None:
        buffer = bytearray()
        try:
            with requests.get(self.url, stream=True, timeout=self.timeout) as response:
                response.raise_for_status()
                self._response = response
                for chunk in response.iter_content(chunk_size=4096):
                    if self._stop.is_set():
                        break
                    if not chunk:
                        continue
                    buffer.extend(chunk)
                    while True:
                        start = buffer.find(b"\xff\xd8")
                        end = buffer.find(b"\xff\xd9", start + 2)
                        if start < 0 or end < 0:
                            if len(buffer) > 4_000_000:
                                del buffer[:-2]
                            break
                        jpeg = bytes(buffer[start : end + 2])
                        del buffer[: end + 2]
                        frame = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
                        if frame is not None:
                            self.on_frame(frame, time.monotonic())
        except Exception as error:
            if not self._stop.is_set() and self.on_error is not None:
                self.on_error(error)
        finally:
            self._response = None
