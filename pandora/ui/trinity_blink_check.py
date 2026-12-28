"""Inline, read-only view of the calibrated Eye Dynamics output."""
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QProgressBar

from pandora.trinity.eye_dynamics import GAP

SIDES = ("left", "right")
EVENTS = ("blink", "wink_left", "wink_right")
COPY = {
    "de": ("Blinzeln testen", "Test ausblenden", "Links", "Rechts",
           "Kein Signal", "Geschlossen", "Lange Schlüsse", "Blinzeln", "Zwinkern links", "Zwinkern rechts",
           "Blinzle, zwinkere mit jedem Auge und schließe beide für eine Sekunde. Ausblenden setzt den Zähler zurück."),
    "es": ("Probar parpadeos", "Ocultar prueba", "Izquierdo", "Derecho",
           "Sin señal", "Cerrado", "Cierres largos", "Parpadeos", "Guiños izq.", "Guiños der.",
           "Usa tu perfil guardado. Parpadea, guiña cada ojo y cierra ambos un segundo. Oculta la prueba para reiniciar."),
    "en": ("Test blinks", "Hide test", "Left", "Right",
           "No signal", "Closed", "Long closures", "Blinks", "Left winks", "Right winks",
           "Uses your saved profile. Blink, wink on each side and close both eyes for a second. Hide to reset."),
    "ja": ("まばたきテスト", "テストを隠す", "左目", "右目",
           "信号なし", "閉じた状態", "長い閉眼", "まばたき", "左ウインク", "右ウインク",
           "保存済みの設定を使います。まばたき、左右のウインク、両目を1秒閉じる動作を試してください。非表示にするとリセットされます。"),
    "zh": ("测试眨眼", "隐藏测试", "左眼", "右眼",
           "无信号", "已闭眼", "长时间闭眼", "眨眼", "左眼眨眼", "右眼眨眼",
           "使用已保存的配置。请眨眼、分别单眼眨眼，再闭上双眼一秒。隐藏测试即可重置。"),
}


class BlinkCounts:
    """Count the same events as tracking. A long closure also needs a
    fresh, uninterrupted sequence of low masks and a measured reopening.
    """
    def __init__(self):
        self.events = Counter()
        self.holds = Counter()
        self.first = {}
        self.last = {}
        self.last_event = None
        self.armed = set()

    def update(self, output):
        pair = []
        for side in SIDES:
            eye = output["eyes"][side]
            camera = eye["camera"]
            stamp = output["lid_times"].get(camera)
            frame = output["lid_ids"].get(camera)
            if stamp is None or frame is None or eye["openness"] is None:
                self.last.pop(side, None)
                self.first.pop(side, None)
                self.armed.discard(side)
                continue
            pair.append((camera, frame, stamp))
            previous = self.last.get(side)
            if previous:
                if frame <= previous[0] or stamp <= previous[1]:
                    continue
                if stamp - previous[1] > GAP:
                    self.first.pop(side, None)
                    self.armed.discard(side)
            self.last[side] = frame, stamp
            if eye["closed"] and side in self.armed:
                self.first.setdefault(side, stamp)
            elif not eye["closed"] and eye["openness"] >= .64:
                start = self.first.pop(side, None)
                # Last *closed* image must itself prove the duration.
                if start is not None and previous and previous[1] - start >= .8:
                    self.holds[side] += 1
                self.armed.add(side)
        event = output["event"]
        if event in EVENTS and len(pair) == 2 and pair != self.last_event:
            self.events[event] += 1
            self.last_event = pair


class BlinkCheck(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        self.hide()
        self.language = "en"
        self.identity = None
        self.counts = BlinkCounts()
        self.bars, self.labels = {}, {}
        layout = QGridLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        for i, side in enumerate(SIDES):
            bar = self.bars[side] = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(18)
            self.labels[side] = QLabel()
            self.labels[side].setWordWrap(True)
            layout.addWidget(self.labels[side], 0, i)
            layout.addWidget(bar, 1, i)
            layout.setColumnStretch(i, 1)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.summary, 2, 0, 1, 2)
        self.display(None)

    def configure(self, language, button, active):
        self.language = language
        c = COPY.get(language, COPY["en"])
        if active != (not self.isHidden()):
            self.identity = None
            self.counts = BlinkCounts()
            self.display(None)
            self.setVisible(active)
        button.setText(c[int(active)])
        button.setToolTip(c[-1])
        self.setToolTip(c[-1])

    def observe(self, output, identity):
        if self.isHidden():
            return
        if self.identity != identity or not output:
            self.identity = identity
            self.counts = BlinkCounts()
        if output:
            self.counts.update(output)
        self.display(output)

    def display(self, output):
        c = COPY.get(self.language, COPY["en"])
        for i, side in enumerate(SIDES):
            eye = output["eyes"][side] if output else None
            level = eye["openness"] if eye else None
            bar = self.bars[side]
            bar.setEnabled(level is not None)
            percent = round(level * 100) if level is not None else 0
            bar.setValue(percent)
            status = c[4] if level is None else f"{percent} %" + (f" · {c[5]}" if eye["closed"] else "")
            text = f"{c[2+i]}  {status}   ·   {c[6]}  {self.counts.holds[side]}"
            if self.labels[side].text() != text:
                self.labels[side].setText(text)
        totals = "     ·     ".join(f"{c[7+i]}  {self.counts.events[k]}" for i,k in enumerate(EVENTS))
        if self.summary.text() != totals:
            self.summary.setText(totals)

