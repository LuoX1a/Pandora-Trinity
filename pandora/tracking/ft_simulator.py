"""Deterministic face-tracking simulator for Pandora benchmarks and IVY preview."""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
import time


def clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, float(value)))
    return value * value * (3.0 - 2.0 * value)


def ease_hold(local: float, duration: float, peak: float = 1.0) -> float:
    """Slow 0→peak→0 gesture used by the visual IVY demonstration."""
    if duration <= 0.0 or local < 0.0 or local > duration:
        return 0.0
    third = duration / 3.0
    if local < third:
        return peak * smoothstep(local / third)
    if local < 2.0 * third:
        return peak
    return peak * (1.0 - smoothstep((local - 2.0 * third) / third))


@dataclass
class SimulationSample:
    active: bool = True
    phase: str = "neutral"
    elapsed: float = 0.0
    left_x: float = 0.0
    left_y: float = 0.0
    right_x: float = 0.0
    right_y: float = 0.0
    left_closure: float = 0.0
    right_closure: float = 0.0
    left_confidence: float = 0.96
    right_confidence: float = 0.96
    left_valid: bool = True
    right_valid: bool = True
    left_pupil_visible: bool = True
    right_pupil_visible: bool = True
    left_semantic_stamp: float = 0.0
    right_semantic_stamp: float = 0.0
    left_squint: float = 0.0
    right_squint: float = 0.0
    cheek_puff_left: float = 0.0
    cheek_puff_right: float = 0.0
    jaw_open: float = 0.0
    jaw_left: float = 0.0
    jaw_right: float = 0.0
    smile_left: float = 0.0
    smile_right: float = 0.0


class FTSimulationEngine:
    """Repeatable patterns that exercise Pandora without IVY hardware.

    ``benchmark`` preserves the established 38-second stress timeline used by
    regression tests. ``visual`` is intentionally slower and human-readable so
    the Live2D IVY reference can be inspected one channel at a time.
    """

    TOTAL_SECONDS = 38.0
    VISUAL_SECONDS = 37.0
    MODES = {"benchmark", "visual"}

    def __init__(self) -> None:
        self.running = False
        self.loop = False
        self.mode = "benchmark"
        self.started_at = 0.0
        self.last_sample = SimulationSample(active=False)
        self.completed_runs = 0

    @property
    def total_seconds(self) -> float:
        return self.VISUAL_SECONDS if self.mode == "visual" else self.TOTAL_SECONDS

    def start(self, loop: bool = False, mode: str = "benchmark") -> None:
        mode = str(mode or "benchmark").lower()
        if mode not in self.MODES:
            mode = "benchmark"
        self.running = True
        self.loop = bool(loop)
        self.mode = mode
        self.started_at = time.perf_counter()
        self.last_sample = SimulationSample(active=True, phase="neutral")

    def stop(self) -> None:
        self.running = False
        self.last_sample = SimulationSample(active=False, phase="stopped")

    @staticmethod
    def _blink(t: float, start: float, close: float = 0.055, hold: float = 0.055, opening: float = 0.115) -> float:
        local = t - start
        if local < 0.0:
            return 0.0
        if local < close:
            return smoothstep(local / close)
        if local < close + hold:
            return 1.0
        if local < close + hold + opening:
            return 1.0 - smoothstep((local - close - hold) / opening)
        return 0.0

    def _timeline(self, t: float) -> SimulationSample:
        """Original stress benchmark. Keep phase timing stable for regressions."""
        sample = SimulationSample(elapsed=t, left_semantic_stamp=t, right_semantic_stamp=t)
        if t < 2.0:
            sample.phase = "neutral"
        elif t < 6.0:
            sample.phase = "horizontal_slow"
            p = (t - 2.0) / 4.0
            x = math.sin((p * 2.0 - 0.5) * math.pi) * 0.90
            sample.left_x = sample.right_x = x
        elif t < 10.0:
            sample.phase = "vertical_slow"
            p = (t - 6.0) / 4.0
            y = math.sin((p * 2.0 - 0.5) * math.pi) * 0.85
            sample.left_y = sample.right_y = y
        elif t < 13.0:
            sample.phase = "saccades_false_blink_guard"
            step = int((t - 10.0) / 0.23)
            x = -0.92 if step % 2 == 0 else 0.92
            y = (-0.55, 0.55, 0.0)[step % 3]
            sample.left_x = sample.right_x = x
            sample.left_y = sample.right_y = y
            spike = 0.78 if ((t - 10.0) % 0.23) < 0.035 else 0.0
            sample.left_closure = spike
            sample.right_closure = spike * 0.92
        elif t < 15.0:
            sample.phase = "left_wink"
            sample.left_closure = self._blink(t, 13.55)
            sample.left_pupil_visible = sample.left_closure < 0.68
        elif t < 17.0:
            sample.phase = "right_wink"
            sample.right_closure = self._blink(t, 15.55)
            sample.right_pupil_visible = sample.right_closure < 0.68
        elif t < 20.0:
            sample.phase = "bilateral_blink"
            sample.left_closure = self._blink(t, 17.55)
            sample.right_closure = self._blink(t, 17.58)
            sample.left_pupil_visible = sample.left_closure < 0.68
            sample.right_pupil_visible = sample.right_closure < 0.68
        elif t < 23.0:
            sample.phase = "double_blink"
            value_a = self._blink(t, 20.35, 0.045, 0.030, 0.090)
            value_b = self._blink(t, 20.72, 0.045, 0.030, 0.090)
            value = max(value_a, value_b)
            sample.left_closure = sample.right_closure = value
            sample.left_pupil_visible = sample.right_pupil_visible = value < 0.68
        elif t < 26.0:
            sample.phase = "sustained_close"
            edge_in = smoothstep((t - 23.25) / 0.09)
            edge_out = 1.0 - smoothstep((t - 25.35) / 0.16)
            value = min(edge_in, edge_out) if t >= 25.35 else edge_in
            sample.left_closure = sample.right_closure = max(0.0, min(1.0, value))
            sample.left_pupil_visible = sample.right_pupil_visible = value < 0.55
        elif t < 29.0:
            sample.phase = "forced_convergence"
            p = smoothstep((t - 26.0) / 0.45)
            sample.left_x = 0.82 * p
            sample.right_x = -0.82 * p
        elif t < 32.0:
            sample.phase = "forced_divergence"
            p = smoothstep((t - 29.0) / 0.45)
            sample.left_x = -0.82 * p
            sample.right_x = 0.82 * p
        elif t < 34.0:
            sample.phase = "left_dropout"
            sample.left_valid = False
            sample.left_confidence = 0.08
            sample.left_pupil_visible = False
            sample.right_x = math.sin((t - 32.0) * math.pi) * 0.72
        elif t < 36.0:
            sample.phase = "right_dropout"
            sample.right_valid = False
            sample.right_confidence = 0.08
            sample.right_pupil_visible = False
            sample.left_y = math.sin((t - 34.0) * math.pi) * 0.72
        else:
            sample.phase = "recovery_neutral"

        # Face channels deliberately overlap the stress benchmark.
        if 2.0 <= t < 6.0:
            wave = 0.5 + 0.5 * math.sin((t - 2.0) * math.pi * 0.5)
            sample.smile_left = wave
            sample.smile_right = wave
        elif 6.0 <= t < 10.0:
            wave = 0.5 + 0.5 * math.sin((t - 6.0) * math.pi * 0.5 - math.pi * 0.5)
            sample.jaw_open = wave
        elif 10.0 <= t < 13.0:
            pulse = 0.75 if ((t - 10.0) % 0.70) < 0.28 else 0.0
            sample.left_squint = pulse
            sample.right_squint = pulse
        elif 13.0 <= t < 15.0:
            sample.smile_left = 0.90
            sample.left_squint = 0.45
        elif 15.0 <= t < 17.0:
            sample.smile_right = 0.90
            sample.right_squint = 0.45
        elif 17.0 <= t < 20.0:
            sample.cheek_puff_left = sample.cheek_puff_right = 0.75
        elif 20.0 <= t < 23.0:
            sample.jaw_open = 0.20 + 0.75 * (0.5 + 0.5 * math.sin((t - 20.0) * math.pi * 1.6))
        elif 26.0 <= t < 29.0:
            sample.jaw_left = smoothstep((t - 26.0) / 0.45)
        elif 29.0 <= t < 32.0:
            sample.jaw_right = smoothstep((t - 29.0) / 0.45)
        elif 32.0 <= t < 34.0:
            sample.cheek_puff_left = 0.85
        elif 34.0 <= t < 36.0:
            sample.cheek_puff_right = 0.85
        return sample

    def _visual_timeline(self, t: float) -> SimulationSample:
        """Slow, readable channel-by-channel demo intended for the IVY stage."""
        s = SimulationSample(elapsed=t, left_semantic_stamp=t, right_semantic_stamp=t)
        if t < 2.0:
            s.phase = "visual_neutral"
        elif t < 5.0:
            s.phase = "visual_look_left"
            v = ease_hold(t - 2.0, 3.0, 0.82)
            s.left_x = s.right_x = -v
        elif t < 8.0:
            s.phase = "visual_look_right"
            v = ease_hold(t - 5.0, 3.0, 0.82)
            s.left_x = s.right_x = v
        elif t < 11.0:
            s.phase = "visual_look_up"
            v = ease_hold(t - 8.0, 3.0, 0.72)
            s.left_y = s.right_y = -v
        elif t < 14.0:
            s.phase = "visual_look_down"
            v = ease_hold(t - 11.0, 3.0, 0.72)
            s.left_y = s.right_y = v
        elif t < 16.5:
            s.phase = "visual_left_wink"
            s.left_closure = ease_hold(t - 14.0, 2.5, 1.0)
            s.left_pupil_visible = s.left_closure < 0.65
        elif t < 19.0:
            s.phase = "visual_right_wink"
            s.right_closure = ease_hold(t - 16.5, 2.5, 1.0)
            s.right_pupil_visible = s.right_closure < 0.65
        elif t < 21.5:
            s.phase = "visual_blink"
            v = ease_hold(t - 19.0, 2.5, 1.0)
            s.left_closure = s.right_closure = v
            s.left_pupil_visible = s.right_pupil_visible = v < 0.65
        elif t < 24.5:
            s.phase = "visual_jaw_open"
            s.jaw_open = ease_hold(t - 21.5, 3.0, 0.92)
        elif t < 27.5:
            s.phase = "visual_smile"
            v = ease_hold(t - 24.5, 3.0, 0.88)
            s.smile_left = s.smile_right = v
            s.left_squint = s.right_squint = v * 0.22
        elif t < 30.5:
            s.phase = "visual_cheek_puff"
            v = ease_hold(t - 27.5, 3.0, 0.82)
            s.cheek_puff_left = s.cheek_puff_right = v
        elif t < 33.0:
            s.phase = "visual_jaw_left"
            s.jaw_left = ease_hold(t - 30.5, 2.5, 0.88)
        elif t < 35.5:
            s.phase = "visual_jaw_right"
            s.jaw_right = ease_hold(t - 33.0, 2.5, 0.88)
        else:
            s.phase = "visual_recovery_neutral"
        return s

    def sample(self, now: float | None = None) -> SimulationSample:
        if not self.running:
            return self.last_sample
        now = time.perf_counter() if now is None else float(now)
        elapsed = max(0.0, now - self.started_at)
        total = self.total_seconds
        if elapsed >= total:
            self.completed_runs += 1
            if self.loop:
                self.started_at = now
                elapsed = 0.0
            else:
                self.running = False
                self.last_sample = SimulationSample(active=False, phase="complete", elapsed=total)
                return self.last_sample
        self.last_sample = self._visual_timeline(elapsed) if self.mode == "visual" else self._timeline(elapsed)
        return self.last_sample

    def snapshot(self) -> dict:
        data = asdict(self.last_sample)
        data.update({
            "running": self.running,
            "loop": self.loop,
            "mode": self.mode,
            "total_seconds": self.total_seconds,
            "completed_runs": self.completed_runs,
        })
        return data
