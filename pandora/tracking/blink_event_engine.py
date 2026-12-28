"""Adaptive blink-event synthesis for Pandora's Wave.

RITNet's semantic eyelid bar is treated as a sensor, not as the value sent
straight to VRChat.  Real IVY streams update the semantic result more slowly
than the 60 Hz UI, so a short human blink can legitimately appear in only one
fresh RITNet sample.  This engine therefore fuses:

* semantic closure and confidence;
* closure velocity;
* pupil visibility/recovery;
* gaze-motion suppression; and
* bilateral timing.

A bilateral candidate may be accepted from one strong fresh sample per eye,
while a unilateral wink receives a short confirmation window.  The visible
animation remains deterministic through independent Blink In/Blink Out times.
"""
from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Dict


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def _smoothstep(value: float) -> float:
    value = _clamp(value)
    return value * value * (3.0 - 2.0 * value)


@dataclass
class BlinkSensorInput:
    raw_closure: float = 0.0
    confidence: float = 0.0
    semantic_timestamp: float = 0.0
    semantic_live: bool = False
    pupil_visible: bool = True
    pupil_age: float = 0.0
    gaze_speed: float = 0.0
    tracking_valid: bool = True
    close_threshold: float | None = None
    open_threshold: float | None = None
    confidence_threshold: float | None = None
    close_velocity: float | None = None


@dataclass
class BlinkEyeOutput:
    closure: float = 0.0
    phase: str = "OPEN"
    event_kind: str = "none"
    raw_closure: float = 0.0
    confidence: float = 0.0
    event_count: int = 0
    suppressed_count: int = 0
    trigger_score: float = 0.0
    evidence: float = 0.0
    pending: bool = False
    raw_velocity: float = 0.0


class _EyeState:
    def __init__(self) -> None:
        self.phase = "OPEN"
        self.phase_started_at = 0.0
        self.event_started_at = 0.0
        self.last_trigger_at = -999.0
        self.last_semantic_timestamp = -1.0
        self.last_fresh_at = 0.0
        self.last_raw = 0.0
        self.raw_velocity = 0.0
        self.release_samples = 0
        self.release_ready = False
        self.event_count = 0
        self.suppressed_count = 0
        self.event_kind = "none"
        self.output = 0.0
        self.raw = 0.0
        self.confidence = 0.0
        self.trigger_score = 0.0
        self.evidence = 0.0
        self.paired = False
        self.motion_guard_until = 0.0
        self.pending_since = 0.0
        self.pending_expires_at = 0.0
        self.pending_peak = 0.0
        self.pending_confidence = 0.0
        self.pending_hard = False
        self.sample_was_fresh = False
        self.pupil_visible = True
        self.tracking_valid = True
        self.close_threshold = 0.72
        self.open_threshold = 0.30
        self.confidence_threshold = 0.46
        self.close_velocity = 1.0

    def pending(self, now: float) -> bool:
        return self.pending_since > 0.0 and now <= self.pending_expires_at

    def clear_pending(self) -> None:
        self.pending_since = 0.0
        self.pending_expires_at = 0.0
        self.pending_peak = 0.0
        self.pending_confidence = 0.0
        self.pending_hard = False


class BlinkEventEngine:
    """Convert noisy semantic closure into reliable blink and wink events."""

    def __init__(
        self,
        blink_in_seconds: float = 0.055,
        blink_out_seconds: float = 0.115,
        close_threshold: float = 0.72,
        open_threshold: float = 0.30,
        confidence_threshold: float = 0.46,
        pair_window_seconds: float = 0.125,
        wink_confirm_seconds: float = 0.070,
        max_gaze_speed: float = 5.5,
        max_closed_seconds: float = 1.50,
        minimum_closed_seconds: float = 0.020,
    ) -> None:
        self.blink_in_seconds = float(blink_in_seconds)
        self.blink_out_seconds = float(blink_out_seconds)
        self.close_threshold = float(close_threshold)
        self.open_threshold = float(open_threshold)
        self.confidence_threshold = float(confidence_threshold)
        self.pair_window_seconds = float(pair_window_seconds)
        self.wink_confirm_seconds = float(wink_confirm_seconds)
        self.max_gaze_speed = float(max_gaze_speed)
        self.max_closed_seconds = float(max_closed_seconds)
        self.minimum_closed_seconds = float(minimum_closed_seconds)
        self.states: Dict[str, _EyeState] = {"left": _EyeState(), "right": _EyeState()}
        self.blink_count = 0
        self.left_wink_count = 0
        self.right_wink_count = 0
        self.last_event_kind = "none"
        self.last_event_at = 0.0

    def configure(self, blink_in_seconds: float | None = None, blink_out_seconds: float | None = None) -> None:
        if blink_in_seconds is not None:
            self.blink_in_seconds = max(0.025, min(0.180, float(blink_in_seconds)))
        if blink_out_seconds is not None:
            self.blink_out_seconds = max(0.045, min(0.300, float(blink_out_seconds)))

    def reset(self) -> None:
        self.states = {"left": _EyeState(), "right": _EyeState()}
        self.blink_count = 0
        self.left_wink_count = 0
        self.right_wink_count = 0
        self.last_event_kind = "none"
        self.last_event_at = 0.0

    def _fresh_sample(self, state: _EyeState, sensor: BlinkSensorInput) -> bool:
        stamp = float(sensor.semantic_timestamp or 0.0)
        if sensor.semantic_live:
            if stamp <= state.last_semantic_timestamp + 1e-6:
                return False
            state.last_semantic_timestamp = stamp
            return True
        # Classic fallback has no independent semantic clock.  Treat each app
        # update as fresh, while its unilateral confirmation remains stricter.
        return True

    def _observe(self, side: str, sensor: BlinkSensorInput, now: float) -> None:
        state = self.states[side]
        raw = _clamp(sensor.raw_closure)
        confidence = _clamp(sensor.confidence)
        state.raw = raw
        state.confidence = confidence
        state.pupil_visible = bool(sensor.pupil_visible)
        state.tracking_valid = bool(sensor.tracking_valid)
        state.close_threshold = _clamp(
            self.close_threshold if sensor.close_threshold is None else sensor.close_threshold,
            0.42, 0.90
        )
        state.open_threshold = _clamp(
            self.open_threshold if sensor.open_threshold is None else sensor.open_threshold,
            0.08, 0.52
        )
        if state.open_threshold >= state.close_threshold - 0.08:
            state.open_threshold = max(0.08, state.close_threshold - 0.16)
        state.confidence_threshold = _clamp(
            self.confidence_threshold if sensor.confidence_threshold is None else sensor.confidence_threshold,
            0.12, 0.75
        )
        state.close_velocity = max(0.35, float(
            1.0 if sensor.close_velocity is None else sensor.close_velocity
        ))
        fresh = self._fresh_sample(state, sensor)
        state.sample_was_fresh = bool(fresh)

        if sensor.gaze_speed > self.max_gaze_speed and sensor.pupil_visible:
            state.motion_guard_until = max(state.motion_guard_until, now + 0.090)
        motion_suspicious = (
            now < state.motion_guard_until
            and sensor.pupil_visible
            and raw < 0.94
        )

        if fresh:
            dt = max(0.018, now - state.last_fresh_at) if state.last_fresh_at > 0.0 else (1.0 / 15.0)
            state.raw_velocity = (raw - state.last_raw) / dt
            state.last_raw = raw
            state.last_fresh_at = now

        closure_strength = _clamp(
            (raw - state.open_threshold) / max(0.05, 1.0 - state.open_threshold)
        )
        score = closure_strength * (0.56 + confidence * 0.44)
        if not sensor.pupil_visible or sensor.pupil_age > 0.050:
            score += 0.17
        velocity_gate = max(0.45, state.close_velocity * 0.58)
        if state.raw_velocity > velocity_gate:
            score += min(0.16, (state.raw_velocity - velocity_gate) * 0.032)
        if not sensor.tracking_valid:
            score *= 0.76
        if motion_suspicious:
            score *= 0.43
        state.trigger_score = _clamp(score)

        hard_close = (
            (raw >= 0.965 and confidence >= 0.54)
            or (raw >= 0.84 and not sensor.pupil_visible and confidence >= 0.36)
        )
        candidate = (
            raw >= state.close_threshold
            and confidence >= state.confidence_threshold
            and (not motion_suspicious or hard_close)
        )
        strong_single_sample = (
            raw >= max(state.close_threshold + 0.10, 0.76)
            and confidence >= max(0.28, state.confidence_threshold)
            and (not motion_suspicious or not sensor.pupil_visible)
        )

        if fresh:
            if candidate or strong_single_sample or hard_close:
                contribution = 0.42 + state.trigger_score * 0.48
                if hard_close:
                    contribution += 0.22
                state.evidence = min(1.35, state.evidence * 0.38 + contribution)
            elif raw <= state.open_threshold:
                state.evidence = max(0.0, state.evidence - 0.80)
            else:
                state.evidence *= 0.48

            if raw >= state.close_threshold and motion_suspicious and not hard_close:
                state.suppressed_count += 1

        should_pending = hard_close or strong_single_sample or state.evidence >= 0.58
        if should_pending and state.phase in {"OPEN", "OPENING"}:
            if state.pending_since <= 0.0:
                state.pending_since = now
            state.pending_expires_at = max(
                state.pending_expires_at,
                now + self.pair_window_seconds + 0.035,
            )
            state.pending_peak = max(state.pending_peak, raw)
            state.pending_confidence = max(state.pending_confidence, confidence)
            state.pending_hard = bool(state.pending_hard or hard_close)
        elif fresh and raw <= state.open_threshold and not state.pending(now):
            state.clear_pending()

        if state.pending_since > 0.0 and now > state.pending_expires_at:
            state.clear_pending()

    def _start_event(self, side: str, now: float, kind: str, paired: bool = False) -> None:
        state = self.states[side]
        state.phase = "CLOSING"
        state.phase_started_at = now
        state.event_started_at = now
        state.last_trigger_at = now
        state.event_count += 1
        state.event_kind = str(kind)
        state.paired = bool(paired)
        state.release_samples = 0
        state.release_ready = False
        state.evidence = 0.0
        state.clear_pending()

    def _start_pair(self, now: float) -> None:
        self._start_event("left", now, "blink", paired=True)
        self._start_event("right", now, "blink", paired=True)
        self.blink_count += 1
        self.last_event_kind = "blink"
        self.last_event_at = now

    def _start_wink(self, side: str, now: float) -> None:
        self._start_event(side, now, "wink", paired=False)
        if side == "left":
            self.left_wink_count += 1
        else:
            self.right_wink_count += 1
        self.last_event_kind = f"{side}_wink"
        self.last_event_at = now

    def _convert_active_to_pair(self, now: float) -> bool:
        left = self.states["left"]
        right = self.states["right"]
        if left.phase == "OPEN" or right.phase == "OPEN":
            return False
        if left.paired and right.paired:
            return True
        if abs(left.last_trigger_at - right.last_trigger_at) > self.pair_window_seconds:
            return False
        start = max(left.last_trigger_at, right.last_trigger_at)
        if left.event_kind == "wink":
            self.left_wink_count = max(0, self.left_wink_count - 1)
        if right.event_kind == "wink":
            self.right_wink_count = max(0, self.right_wink_count - 1)
        for state in (left, right):
            if state.phase == "CLOSING":
                state.phase_started_at = start
            state.event_kind = "blink"
            state.paired = True
        self.blink_count += 1
        self.last_event_kind = "blink"
        self.last_event_at = now
        return True

    def _classify_pending(self, now: float) -> None:
        left = self.states["left"]
        right = self.states["right"]
        left_pending = left.pending(now) and left.phase in {"OPEN", "OPENING"}
        right_pending = right.pending(now) and right.phase in {"OPEN", "OPENING"}

        # Bilateral rescue: a real short blink can be only one semantic sample
        # long and individual confidence may be modest, even while both RAW
        # bars clearly close together. Bilateral agreement is itself strong
        # evidence, so accept correlated closure without relaxing unilateral
        # wink thresholds. Motion guards still reject simultaneous saccade
        # artifacts unless the closure is nearly complete or a pupil vanished.
        both_available = left.phase in {"OPEN", "OPENING"} and right.phase in {"OPEN", "OPENING"}
        semantic_aligned = abs(left.last_fresh_at - right.last_fresh_at) <= self.pair_window_seconds
        raw_floor = min(left.raw, right.raw)
        confidence_sum = left.confidence + right.confidence
        velocity_sum = max(0.0, left.raw_velocity) + max(0.0, right.raw_velocity)
        pupil_loss = (not left.pupil_visible) or (not right.pupil_visible)
        motion_guarded = now < left.motion_guard_until or now < right.motion_guard_until
        bilateral_credible = (
            raw_floor >= 0.70
            and confidence_sum >= 0.60
            and (velocity_sum >= 1.20 or raw_floor >= 0.84 or pupil_loss)
            and (not motion_guarded or raw_floor >= 0.92 or pupil_loss)
        )
        if both_available and semantic_aligned and bilateral_credible:
            self._start_pair(now)
            return

        if left_pending and right_pending:
            close_enough = abs(left.pending_since - right.pending_since) <= self.pair_window_seconds
            credible = (
                left.pending_peak >= left.close_threshold
                and right.pending_peak >= right.close_threshold
                and (left.evidence + right.evidence >= 0.90 or left.pending_hard or right.pending_hard)
            )
            if close_enough and credible:
                self._start_pair(now)
                return

        for side, other_side in (("left", "right"), ("right", "left")):
            state = self.states[side]
            other = self.states[other_side]
            if not state.pending(now) or state.phase not in {"OPEN", "OPENING"}:
                continue
            age = now - state.pending_since
            other_may_pair = other.pending(now) and abs(other.pending_since - state.pending_since) <= self.pair_window_seconds
            if other_may_pair:
                continue
            # A wink is deliberately held for a few milliseconds so a slightly
            # delayed second camera can still turn it into a synchronized blink.
            # Classic can briefly lose one pupil at the edge of the ROI. A
            # unilateral wink therefore requires stronger, sustained evidence
            # than a bilateral blink. This keeps normal blinks responsive while
            # preventing a single tracking dropout from closing one avatar eye.
            unilateral_ready = (
                age >= max(self.wink_confirm_seconds, 0.085)
                and state.pending_peak >= 0.88
                and state.pending_confidence >= 0.58
                and (state.pending_hard or state.evidence >= 0.95)
            )
            if unilateral_ready:
                self._start_wink(side, now)

    def _advance_phase(self, side: str, sensor: BlinkSensorInput, now: float) -> None:
        state = self.states[side]
        raw = _clamp(sensor.raw_closure)
        confidence = _clamp(sensor.confidence)
        fresh = bool(state.sample_was_fresh)

        if state.phase == "CLOSING":
            progress = (now - state.phase_started_at) / max(0.001, self.blink_in_seconds)
            state.output = _smoothstep(progress)
            if progress >= 1.0:
                state.output = 1.0
                state.phase = "CLOSED"
                state.phase_started_at = now

        elif state.phase == "CLOSED":
            state.output = 1.0
            open_by_metric = raw <= state.open_threshold
            pupil_recovered = sensor.pupil_visible and sensor.pupil_age <= 0.20
            recovered = (
                sensor.tracking_valid
                and pupil_recovered
                and (open_by_metric or (raw <= max(0.42, state.open_threshold + 0.10) and confidence >= 0.22))
            )
            if fresh:
                state.release_samples = state.release_samples + 1 if recovered else 0
            state.release_ready = bool(
                state.release_samples >= 1
                and now - state.phase_started_at >= self.minimum_closed_seconds
            )
            timed_out = (
                (not sensor.tracking_valid or not sensor.semantic_live)
                and now - state.event_started_at >= self.max_closed_seconds
            ) or now - state.event_started_at >= 8.0
            if timed_out:
                state.release_ready = True
            if state.release_ready and not state.paired:
                state.phase = "OPENING"
                state.phase_started_at = now
                state.release_samples = 0
                state.release_ready = False

        elif state.phase == "OPENING":
            progress = (now - state.phase_started_at) / max(0.001, self.blink_out_seconds)
            state.output = 1.0 - _smoothstep(progress)
            if progress >= 1.0:
                state.output = 0.0
                state.phase = "OPEN"
                state.phase_started_at = now
                state.event_kind = "none"
                state.paired = False
                state.release_ready = False

        else:
            state.output = 0.0
            state.phase = "OPEN"

    def _sync_pair_release(self, now: float) -> None:
        left = self.states["left"]
        right = self.states["right"]
        if not (left.paired and right.paired):
            return
        if left.phase == "CLOSED" and right.phase == "CLOSED":
            if left.release_ready and right.release_ready:
                for state in (left, right):
                    state.phase = "OPENING"
                    state.phase_started_at = now
                    state.release_samples = 0
                    state.release_ready = False
        elif left.phase == "OPENING" and right.phase == "CLOSED" and right.release_ready:
            right.phase = "OPENING"
            right.phase_started_at = left.phase_started_at
            right.release_ready = False
        elif right.phase == "OPENING" and left.phase == "CLOSED" and left.release_ready:
            left.phase = "OPENING"
            left.phase_started_at = right.phase_started_at
            left.release_ready = False

    def _output(self, side: str, now: float) -> BlinkEyeOutput:
        state = self.states[side]
        return BlinkEyeOutput(
            closure=_clamp(state.output),
            phase=state.phase,
            event_kind=state.event_kind,
            raw_closure=state.raw,
            confidence=state.confidence,
            event_count=state.event_count,
            suppressed_count=state.suppressed_count,
            trigger_score=state.trigger_score,
            evidence=state.evidence,
            pending=state.pending(now),
            raw_velocity=state.raw_velocity,
        )

    def update(
        self,
        left: BlinkSensorInput,
        right: BlinkSensorInput,
        now: float | None = None,
    ) -> dict[str, BlinkEyeOutput]:
        now = time.perf_counter() if now is None else float(now)
        self._observe("left", left, now)
        self._observe("right", right, now)

        self._classify_pending(now)

        # If a very strong unilateral event started immediately and the second
        # camera follows within the pair window, convert both to one blink.
        left_state = self.states["left"]
        right_state = self.states["right"]
        if left_state.phase != "OPEN" and right_state.pending(now) and right_state.phase in {"OPEN", "OPENING"}:
            self._start_wink("right", now)
            self._convert_active_to_pair(now)
        elif right_state.phase != "OPEN" and left_state.pending(now) and left_state.phase in {"OPEN", "OPENING"}:
            self._start_wink("left", now)
            self._convert_active_to_pair(now)
        else:
            self._convert_active_to_pair(now)

        self._advance_phase("left", left, now)
        self._advance_phase("right", right, now)
        self._sync_pair_release(now)

        return {"left": self._output("left", now), "right": self._output("right", now)}

    def snapshot(self) -> dict:
        data = {
            "blink_in_ms": round(self.blink_in_seconds * 1000.0, 1),
            "blink_out_ms": round(self.blink_out_seconds * 1000.0, 1),
            "blink_count": self.blink_count,
            "left_wink_count": self.left_wink_count,
            "right_wink_count": self.right_wink_count,
            "last_event_kind": self.last_event_kind,
            "eyes": {},
        }
        now = time.perf_counter()
        for side, state in self.states.items():
            data["eyes"][side] = {
                "phase": state.phase,
                "event_kind": state.event_kind,
                "output": state.output,
                "raw": state.raw,
                "confidence": state.confidence,
                "trigger_score": state.trigger_score,
                "evidence": state.evidence,
                "pending": state.pending(now),
                "pending_peak": state.pending_peak,
                "raw_velocity": state.raw_velocity,
                "event_count": state.event_count,
                "suppressed_count": state.suppressed_count,
                "paired": state.paired,
                "close_threshold": state.close_threshold,
                "open_threshold": state.open_threshold,
                "confidence_threshold": state.confidence_threshold,
            }
        return data
