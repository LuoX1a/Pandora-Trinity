"""Deterministic Blink v1 state machine for Pandora's Wave: New Horizons.

Classic remains authoritative. A fresh high-confidence GazeML iris can veto a
pending Classic loss, but it can never close or reopen an eye on its own.
"""
from __future__ import annotations

from dataclasses import dataclass
import time


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _smoothstep(value: float) -> float:
    t = _clamp01(value)
    return t * t * (3.0 - 2.0 * t)


@dataclass
class BlinkV1Config:
    loss_confirm_s: float = 0.060
    edge_loss_confirm_s: float = 0.120
    evidence_loss_confirm_s: float = 0.060
    close_s: float = 0.055
    reappear_confirm_s: float = 0.035
    open_s: float = 0.115
    gazeml_veto_confidence: float = 0.32


class BlinkV1Controller:
    """Small per-eye state machine producing canonical closure in [0, 1]."""

    def __init__(self, config: BlinkV1Config | None = None):
        self.config = config or BlinkV1Config()
        self.reset()

    def reset(self) -> None:
        self.phase = "OPEN"
        self.closure = 0.0
        self.loss_started_at = 0.0
        self.reappear_started_at = 0.0
        self.transition_started_at = 0.0
        self.transition_from = 0.0
        self.last_reason = "startup"
        self.gazeml_veto_active = False
        self.edge_guard_active = False
        self.preclose_evidence_active = False

    def configure(self, close_s: float | None = None, open_s: float | None = None) -> None:
        if close_s is not None:
            self.config.close_s = max(0.025, float(close_s))
        if open_s is not None:
            self.config.open_s = max(0.040, float(open_s))

    def _begin_closing(self, now: float, reason: str) -> None:
        self.phase = "CLOSING"
        self.transition_started_at = now
        self.transition_from = self.closure
        self.reappear_started_at = 0.0
        self.last_reason = reason

    def _begin_opening(self, now: float) -> None:
        self.phase = "OPENING"
        self.transition_started_at = now
        self.transition_from = self.closure
        self.loss_started_at = 0.0
        self.last_reason = "classic_reacquired"

    def update(
        self,
        pupil_detected: bool,
        *,
        had_stable_lock: bool,
        gazeml_confidence: float = 0.0,
        near_roi_edge: bool = False,
        preclose_evidence: bool = False,
        now: float | None = None,
    ) -> tuple[float, str]:
        now = time.perf_counter() if now is None else float(now)
        pupil_detected = bool(pupil_detected)
        had_stable_lock = bool(had_stable_lock)
        gaze_conf = max(0.0, float(gazeml_confidence or 0.0))
        self.gazeml_veto_active = False
        self.edge_guard_active = bool(near_roi_edge)
        self.preclose_evidence_active = bool(preclose_evidence and not near_roi_edge)

        if pupil_detected:
            self.loss_started_at = 0.0
            self.gazeml_veto_active = False

            if self.phase == "OPEN":
                self.closure = 0.0
                self.reappear_started_at = 0.0
                self.last_reason = "classic_visible"
                return 0.0, self.phase

            if self.phase in {"CLOSING", "CLOSED"}:
                if self.reappear_started_at <= 0.0:
                    self.reappear_started_at = now
                    self.last_reason = "classic_reappear_pending"
                if now - self.reappear_started_at < self.config.reappear_confirm_s:
                    return _clamp01(self.closure), self.phase
                self._begin_opening(now)

            if self.phase == "OPENING":
                duration = max(1e-4, self.config.open_s)
                t = (now - self.transition_started_at) / duration
                # transition_from may be below 1.0 if the closure was interrupted.
                self.closure = self.transition_from * (1.0 - _smoothstep(t))
                if t >= 1.0:
                    self.closure = 0.0
                    self.phase = "OPEN"
                    self.reappear_started_at = 0.0
                    self.last_reason = "open"
                return _clamp01(self.closure), self.phase

        # Missing Classic pupil.
        self.reappear_started_at = 0.0
        if self.phase == "OPENING":
            # A new loss during reopening reverses smoothly from the current pose.
            self._begin_closing(now, "classic_lost_while_opening")

        if self.phase == "OPEN":
            if not had_stable_lock:
                self.loss_started_at = 0.0
                self.closure = 0.0
                self.last_reason = "no_stable_lock"
                return 0.0, self.phase

            if gaze_conf >= self.config.gazeml_veto_confidence:
                # Advisory GazeML can only veto a pending close while still OPEN.
                self.loss_started_at = 0.0
                self.gazeml_veto_active = True
                self.closure = 0.0
                self.last_reason = "gazeml_veto"
                return 0.0, self.phase

            if self.loss_started_at <= 0.0:
                self.loss_started_at = now
                self.last_reason = "classic_loss_pending"
            confirm_s = (
                self.config.edge_loss_confirm_s
                if near_roi_edge
                else self.config.evidence_loss_confirm_s
                if self.preclose_evidence_active
                else self.config.loss_confirm_s
            )
            if now - self.loss_started_at < confirm_s:
                self.last_reason = (
                    "edge_guard" if near_roi_edge
                    else "preclose_pending" if self.preclose_evidence_active
                    else "classic_loss_pending"
                )
                return 0.0, self.phase
            self._begin_closing(now, "preclose_confirmed" if self.preclose_evidence_active else "classic_loss_confirmed")

        if self.phase == "CLOSING":
            duration = max(1e-4, self.config.close_s)
            t = (now - self.transition_started_at) / duration
            self.closure = self.transition_from + (1.0 - self.transition_from) * _smoothstep(t)
            if t >= 1.0:
                self.closure = 1.0
                self.phase = "CLOSED"
                self.last_reason = "closed"
            return _clamp01(self.closure), self.phase

        if self.phase == "CLOSED":
            # Deliberately hold closed for any duration. A long Classic loss does
            # not synthesize repeated blinks or reopen a genuinely closed eye.
            self.closure = 1.0
            self.last_reason = "closed_hold"
            return 1.0, self.phase

        return _clamp01(self.closure), self.phase
