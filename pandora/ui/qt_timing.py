"""Opt-in, bounded measurements for the GUI thread."""
from functools import wraps
import logging
import os
import time

from PySide6.QtCore import QObject, QTimer, Qt


class QtTiming(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.samples = {}
        self.last_tick = time.perf_counter()
        self.last_report = self.last_tick
        self.timer = QTimer(self, interval=50, timerType=Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    @classmethod
    def enabled(cls, parent):
        return cls(parent) if os.environ.get('PANDORA_QT_TIMING') == '1' else None

    def tick(self):
        now = time.perf_counter()
        self.record('gui_heartbeat', (now - self.last_tick) * 1000)
        self.last_tick = now
        if now - self.last_report < 30:
            return
        self.last_report = now
        details = ', '.join(f'{name} max={peak:.1f}ms n={count}'
                            for name, (count, peak) in self.samples.items())
        logging.getLogger('pandora.ui.timing').info('%s', details)
        self.samples.clear()

    def record(self, name, elapsed_ms):
        count, peak = self.samples.get(name, (0, 0.0))
        self.samples[name] = count + 1, max(peak, elapsed_ms)


def measure_ui(method):
    @wraps(method)
    def timed(self, *args, **kwargs):
        monitor = getattr(self, '_qt_timing', None)
        if monitor is None:
            return method(self, *args, **kwargs)
        started = time.perf_counter()
        try:
            return method(self, *args, **kwargs)
        finally:
            monitor.record(method.__name__, (time.perf_counter() - started) * 1000)
    return timed
