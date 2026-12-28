"""Fractional cadence without halving 30 FPS input to satisfy a 24 Hz limit."""
class RateGate:
    def __init__(self, hz):
        self.interval = 1.0 / max(1.0, float(hz))
        self.next_at = 0.0

    def due(self, now):
        if now + 1e-9 < self.next_at:
            return False
        if now - self.next_at >= self.interval:
            self.next_at = now + self.interval
        else:
            self.next_at += self.interval
        return True
