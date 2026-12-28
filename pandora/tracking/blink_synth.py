from __future__ import annotations

from dataclasses import dataclass
import time


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


@dataclass
class BlinkSynthesisConfig:
    probability_threshold: float = 0.68
    wink_close_threshold: float = 0.92
    wink_other_open_threshold: float = 0.28
    wink_confirm_s: float = 0.075
    blink_duration_s: float = 0.22
    blink_close_s: float = 0.055
    blink_hold_s: float = 0.035
    blink_cooldown_s: float = 0.12
    sustained_close_s: float = 0.30


class BlinkSynthesisController:
    """Turns noisy per-eye closure into deliberate blink/wink events.

    A bilateral blink is synthetic and smooth.  A unilateral wink is emitted
    only after one eye is very confidently closed while the other remains open.
    This deliberately avoids exposing ordinary partial-loss noise directly to
    OSC.
    """

    def __init__(self, config: BlinkSynthesisConfig | None = None):
        self.config = config or BlinkSynthesisConfig()
        self.reset()

    def reset(self) -> None:
        now = time.perf_counter()
        self.previous = {"left": 0.0, "right": 0.0}
        self.previous_time = now
        self.blink_started_at = 0.0
        self.last_blink_ended_at = -10.0
        self.wink_started_at = {"left": 0.0, "right": 0.0}
        self.side_close_started_at = {"left": 0.0, "right": 0.0}
        self.sustained_bilateral_started_at = 0.0
        self.manual_pending = False
        self.last_probability = 0.0
        self.last_mode = "OPEN"

    def configure_probability_threshold(self, value: float) -> None:
        self.config.probability_threshold = _clamp(value, 0.45, 0.90)

    def trigger_blink(self) -> None:
        self.manual_pending = True

    def side_duration(self, side: str, now: float | None = None) -> float:
        stamp = float(self.side_close_started_at.get(side, 0.0) or 0.0)
        if stamp <= 0.0:
            return 0.0
        return max(0.0, float(now if now is not None else time.perf_counter()) - stamp)

    def _envelope(self, elapsed: float) -> float:
        cfg = self.config
        if elapsed <= 0.0:
            return 0.0
        close_end = cfg.blink_close_s
        hold_end = close_end + cfg.blink_hold_s
        if elapsed < close_end:
            x = elapsed / max(0.001, close_end)
            return x * x * (3.0 - 2.0 * x)
        if elapsed < hold_end:
            return 1.0
        if elapsed < cfg.blink_duration_s:
            x = (elapsed - hold_end) / max(0.001, cfg.blink_duration_s - hold_end)
            smooth = x * x * (3.0 - 2.0 * x)
            return 1.0 - smooth
        return 0.0

    def _probability(self, left: float, right: float, lv: float, rv: float, left_phase: str, right_phase: str) -> float:
        pair = min(left, right)
        similarity = 1.0 - abs(left - right)
        coherence = max(left, right) * _clamp(similarity)
        simultaneous_rise = _clamp(min(max(lv, 0.0), max(rv, 0.0)) / 7.0)
        semantic = 1.0 if left_phase in {"CLOSING", "CLOSED"} and right_phase in {"CLOSING", "CLOSED"} else 0.0
        # Pair strength dominates. Similarity and simultaneous rise distinguish
        # a real blink from a one-eye tracking dropout.
        return _clamp(0.46 * pair + 0.26 * coherence + 0.20 * simultaneous_rise + 0.08 * semantic)

    def update(self, left: float, right: float, *, now: float | None = None, left_phase: str = "OPEN", right_phase: str = "OPEN") -> dict:
        now = float(now if now is not None else time.perf_counter())
        left = _clamp(left)
        right = _clamp(right)
        dt = max(0.001, now - self.previous_time)
        lv = (left - self.previous["left"]) / dt
        rv = (right - self.previous["right"]) / dt
        self.previous.update(left=left, right=right)
        self.previous_time = now

        for side, value in (("left", left), ("right", right)):
            if value >= self.config.wink_close_threshold:
                if self.side_close_started_at[side] <= 0.0:
                    self.side_close_started_at[side] = now
            else:
                self.side_close_started_at[side] = 0.0

        probability = self._probability(left, right, lv, rv, left_phase, right_phase)
        self.last_probability = probability

        active_blink = self.blink_started_at > 0.0
        if self.manual_pending and not active_blink:
            self.blink_started_at = now
            self.manual_pending = False
            active_blink = True
        elif (
            not active_blink
            and now - self.last_blink_ended_at >= self.config.blink_cooldown_s
            and probability >= self.config.probability_threshold
            and left >= 0.32
            and right >= 0.32
        ):
            self.blink_started_at = now
            active_blink = True

        if active_blink:
            elapsed = now - self.blink_started_at
            if elapsed < self.config.blink_duration_s:
                value = self._envelope(elapsed)
                self.last_mode = "BLINK"
                return {"left": value, "right": value, "probability": probability, "mode": "BLINK"}
            self.blink_started_at = 0.0
            self.last_blink_ended_at = now

        # A true prolonged binocular close stays closed after the short blink
        # pulse instead of generating repeated blinks.
        if left >= 0.90 and right >= 0.90:
            if self.sustained_bilateral_started_at <= 0.0:
                self.sustained_bilateral_started_at = now
            elif now - self.sustained_bilateral_started_at >= self.config.sustained_close_s:
                self.last_mode = "HOLD"
                return {"left": 1.0, "right": 1.0, "probability": probability, "mode": "HOLD"}
        else:
            self.sustained_bilateral_started_at = 0.0

        # Winks are deliberately strict.  One eye must be essentially closed,
        # the other clearly open, and this must persist for several frames.
        for side, value, other in (("left", left, right), ("right", right, left)):
            qualifies = (
                value >= self.config.wink_close_threshold
                and other <= self.config.wink_other_open_threshold
                and probability < self.config.probability_threshold
            )
            if qualifies:
                if self.wink_started_at[side] <= 0.0:
                    self.wink_started_at[side] = now
            else:
                self.wink_started_at[side] = 0.0

        left_wink = self.wink_started_at["left"] > 0.0 and now - self.wink_started_at["left"] >= self.config.wink_confirm_s
        right_wink = self.wink_started_at["right"] > 0.0 and now - self.wink_started_at["right"] >= self.config.wink_confirm_s
        if left_wink and not right_wink:
            self.last_mode = "WINK_LEFT"
            return {"left": left, "right": 0.0, "probability": probability, "mode": "WINK_LEFT"}
        if right_wink and not left_wink:
            self.last_mode = "WINK_RIGHT"
            return {"left": 0.0, "right": right, "probability": probability, "mode": "WINK_RIGHT"}

        self.last_mode = "OPEN"
        return {"left": 0.0, "right": 0.0, "probability": probability, "mode": "OPEN"}
