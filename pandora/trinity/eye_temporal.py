"""Track RITNet evidence without promoting an old pupil position to a new sample."""
from dataclasses import dataclass


HOLD_SECONDS = 0.12
ACQUISITION_FRAMES = 2


@dataclass(frozen=True)
class PupilObservation:
    frame_id: int
    observed_monotonic: float
    pupil_original_px: tuple
    confidence: float


class EyeTemporalState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.last = None
        self.previous_centers = None
        self.last_frame_id = None
        self.last_observed = None
        self.strong_run = 0

    def update(self, result, frame_id, observed):
        """Annotate this result in place; held and candidate coordinates are separate."""
        if self.last_frame_id is not None and frame_id <= self.last_frame_id:
            return False
        if self.last_observed is not None and observed <= self.last_observed:
            return False
        interrupted = self.last_observed is not None and observed - self.last_observed >= HOLD_SECONDS
        if interrupted:
            self.strong_run = 0
        self.last_frame_id, self.last_observed = frame_id, observed

        geometry_valid = bool(result['valid'] and result['pupil_frame'] is not None)
        self.strong_run = min(ACQUISITION_FRAMES, self.strong_run + 1) if geometry_valid else 0
        valid = geometry_valid and self.strong_run >= ACQUISITION_FRAMES
        held = None
        centers = None
        if valid:
            confidence = result['quality_score']
            state = 'valid'
            self.last = PupilObservation(frame_id, observed, result['pupil_frame'], confidence)
            iris=(result.get("ocular_geometry") or {}).get("iris_center")
            if iris is not None:
                measured={"pupil":tuple(result["pupil_frame"]),
                          "iris":(iris[0]*result["frame_width"],iris[1]*result["frame_height"])}
                centers=measured
                if self.previous_centers and not interrupted:
                    previous_at,previous=self.previous_centers
                    # Two measured frames only. Limit equivalent constant-velocity lag to 5 ms.
                    weight=min(.25,.005/(observed-previous_at))
                    centers={key:tuple(v+weight*(old-v) for v,old in zip(xy,previous[key]))
                             for key,xy in measured.items()}
                self.previous_centers=observed,measured
            else:
                self.previous_centers=None
        else:
            self.previous_centers=None
            last = self.last
            age = observed - last.observed_monotonic if last is not None else HOLD_SECONDS
            if last is not None and age < HOLD_SECONDS:
                confidence = last.confidence * (1.0 - age / HOLD_SECONDS)
                held = {'frame_id': last.frame_id, 'observed_monotonic': last.observed_monotonic,
                        'pupil_original_px': last.pupil_original_px, 'age_ms': age * 1000,
                        'confidence': confidence}
            else:
                confidence = result['quality_score'] / ACQUISITION_FRAMES if geometry_valid else 0.0
                self.last = None
            state = 'uncertain' if geometry_valid or held or result.get('pupil_candidate_frame') else 'lost'
            result['pupil_frame'] = None
            result['pupil_norm'] = None

        result.update(geometry_valid=geometry_valid, valid=valid, tracking_state=state,refined_centers_px=centers,
                      tracking_confidence=confidence, held_observation=held)
        return True
