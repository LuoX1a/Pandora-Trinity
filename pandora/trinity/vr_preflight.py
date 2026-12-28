"""Per-source observations; transport, anatomy and calibration eligibility have distinct lifetimes."""
from collections import deque

from .ocular_calibration import compact, near_anchor
from .vr_calibration import contract_problem, verified_eye


class EyeGate:
    def __init__(self):
        self.history = deque(maxlen=96)
        self.generation = None
        self.last_id = self.last_stamp = -1
        self.last_open = None

    def observe(self, sample, now, baseline):
        s = sample or {}
        stamp = s.get("observed_monotonic") or 0.
        frame = s.get("frame_id", 0)
        generation = s.get("capture_generation", s.get("source_generation"))
        if self.generation != generation:
            self.__init__()
            self.generation = generation
        capture_t = s.get("capture_t", stamp)
        geom = s.get("ocular_geometry") or {}
        frac = geom.get("fractions") or (0., 0., 0.)
        areas = s.get("raw_class_areas_px")
        iris, pupil = (bool(areas[2]), bool(areas[3])) if areas else (frac[1]>0, frac[2]>0)
        mask = s.get("segmentation_raw") is not None
        fresh = bool(stamp and 0 <= now-stamp <= .20)
        camera = bool(capture_t and 0 <= now-capture_t <= .50)
        reason = ""
        angle = s.get("rotation_clockwise")
        if s.get("stream_connected") is False: reason = "conexión MJPEG inactiva"
        elif not camera: reason = "sin fotogramas recientes de cámara"
        elif not mask: reason = "sin máscara RAW"
        elif s.get("source_generation") != generation: reason = "inferencia de otra generación"
        elif not fresh: reason = "timestamp futuro" if stamp>now else "máscara RAW antigua"
        elif frame < self.last_id or stamp < self.last_stamp or (frame==self.last_id and stamp!=self.last_stamp):
            reason = "inferencia fuera de orden"
        elif angle not in (0,90,180,270) or tuple(s.get("frame_size_px") or ()) != ((480,640) if angle in (90,270) else (640,480)):
            reason = "orientación o dimensiones incompatibles"
        else: reason = contract_problem(s)
        transport_ok = not reason
        # A connected surface with supported iris and pupil is sufficient for the
        # readiness indication. A clipped contour can never enter a gaze fit.
        anatomy = bool(transport_ok and frac[1]>0 and frac[2]>0 and
                      (geom.get("iris_center") or geom.get("gaze_features")) and geom.get("opening",0)>0)
        measured = verified_eye(s) if transport_ok else None
        gaze = bool(measured and measured["tracking_state"]=="valid")
        anchored = False
        if measured and baseline:
            row = compact(measured)
            anchored = near_anchor(row,baseline)
            if anchored and gaze and row["opening"] >= .78*baseline["open"]:
                self.last_open = stamp
            # A partially visible pupil can survive deep occlusion. Restrict a
            # contraction to aperture data even when the network found its centre.
            if gaze and row["opening"] < .70*baseline["open"]:
                gaze = False
                measured = dict(measured, tracking_state="lid_only", quality_score=0.,
                                ocular_geometry=dict(geom,gaze_features=None))
        lid = gaze
        if measured and not gaze:
            lid = bool(anchored and self.last_open is not None and 0 <= stamp-self.last_open <= 1.6
                       and 0 < row["opening"] < .82*baseline["open"])
            if not lid: measured = None
        if not reason and not gaze:
            flags = s.get("quality_flags") or ()
            if lid: reason = "solo apertura medida"
            elif not geom: reason = "sin superficie ocular medible"
            elif geom.get("clipped"): reason = "superficie ocular cortada por el borde"
            elif not iris or not pupil: reason = "iris o pupila ocultos; sin cierre verificable"
            else: reason = ", ".join(flags) or "geometría o estabilidad insuficiente"
        if transport_ok and frame != self.last_id:
            self.history.append((stamp, anatomy))
            self.last_id, self.last_stamp = frame, stamp
        while self.history and now-self.history[0][0]>1.5:
            self.history.popleft()
        positives = [t for t,yes in self.history if yes]
        stable = bool(len(positives)>=max(6,.35*len(self.history)) and now-positives[-1]<=.45)
        report = dict(capture_id=s.get("capture_id",frame), capture_t=capture_t,
            capture_generation=generation, source_generation=s.get("source_generation"), frame_id=frame,
            inference_id=s.get("inference_id",0), inference_t=s.get("result_monotonic") or 0., t=stamp,
            stream_connected=s.get("stream_connected"), camera=camera, mask=mask, recent=fresh, iris=iris, pupil=pupil, anatomy=anatomy,
            gaze=gaze, lid=lid, stable=stable, quality=s.get("quality_score",0.),
            confidence=s.get("tracking_confidence",0.), state=s.get("tracking_state",""),
            discarded_generation=s.get("discarded_generation"), flags=s.get("quality_flags") or [], opening=geom.get("opening"), reason=reason or "aceptada")
        return report, measured, transport_ok

