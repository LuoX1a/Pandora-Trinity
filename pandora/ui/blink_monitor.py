from __future__ import annotations
from pandora.ui.release_text import LOCALIZED, phase_label

from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtWidgets import (
    QWidget, QLabel, QProgressBar, QGridLayout, QHBoxLayout, QVBoxLayout,
    QPushButton, QCheckBox, QSlider,
)

RAW_COLOR = "#ff6fae"
INTERPRETED_COLOR = "#55d6e8"
OUTPUT_COLOR = "#ffd166"
TRACK_COLOR = "#252b34"
TEXT_COLOR = "#f6f7fb"
MUTED_COLOR = "#aeb7c4"
PANEL_COLOR = "#10151c"
BORDER_COLOR = "#475160"

COPY = {
    "es": {
        "title": "PANDORA · MONITOR DE PARPADEO", "click": "Ignorar clics",
        "click_tip": "Los clics atraviesan el monitor hacia VRChat. Usa la pestaña amarilla o F9 para recuperarlo.",
        "rescue_title": "Recuperar monitor Pandora", "rescue": "RECUPERAR MONITOR · F9",
        "rescue_tip": "Desactiva Ignorar clics y devuelve el control al monitor",
        "raw_legend": "RAW NORMALIZADO", "interpreted_legend": "INTERPRETADO", "output_legend": "SALIDA OSC",
        "left": "IZQ", "right": "DER", "last": "último", "pending": "PENDIENTE",
        "waiting": "esperando datos", "no_profile": "sin perfil", "opacity": "Opacidad",
        "waiting_avatar": "esperando avatar", "unsupported": "sin soporte", "simple_bool": "Bool",
        "binary_axes": "binarios", "split_axes": "ejes", "derived": "v2",
        "OPEN": "ABIERTO", "CLOSING": "CERRANDO", "CLOSED": "CERRADO", "OPENING": "ABRIENDO",
        "BLINK": "PARPADEO", "PARTIAL": "PARCIAL", "CLOSING_FAST": "CIERRE RÁPIDO", "CLOSING_SLOW": "CIERRE LENTO",
    },
    "en": {
        "title": "PANDORA · BLINK MONITOR", "click": "Ignore mouse clicks",
        "click_tip": "Clicks pass through the monitor to VRChat. Use the yellow rescue tab or F9 to recover it.",
        "rescue_title": "Recover Pandora monitor", "rescue": "RECOVER MONITOR · F9",
        "rescue_tip": "Disables click-through and restores monitor control",
        "raw_legend": "NORMALIZED RAW", "interpreted_legend": "INTERPRETED", "output_legend": "OSC OUTPUT",
        "left": "LEFT", "right": "RIGHT", "last": "last", "pending": "PENDING",
        "waiting": "waiting for data", "no_profile": "no profile", "opacity": "Opacity",
        "waiting_avatar": "waiting for avatar", "unsupported": "unsupported", "simple_bool": "Bool",
        "binary_axes": "binary", "split_axes": "axes", "derived": "v2",
        "OPEN": "OPEN", "CLOSING": "CLOSING", "CLOSED": "CLOSED", "OPENING": "OPENING",
        "BLINK": "BLINK", "PARTIAL": "PARTIAL", "CLOSING_FAST": "CLOSING FAST", "CLOSING_SLOW": "CLOSING SLOW",
    },
    "zh": {
        "title": "PANDORA · 眨眼监视器", "click": "忽略鼠标点击",
        "click_tip": "点击会穿过监视器传递到 VRChat。使用黄色恢复标签或 F9 重新控制。",
        "rescue_title": "恢复 Pandora 监视器", "rescue": "恢复监视器 · F9",
        "rescue_tip": "关闭点击穿透并恢复监视器控制",
        "raw_legend": "标准化 RAW", "interpreted_legend": "解释值", "output_legend": "OSC 输出",
        "left": "左", "right": "右", "last": "最近", "pending": "等待确认",
        "waiting": "等待数据", "no_profile": "无配置", "opacity": "不透明度",
        "waiting_avatar": "等待虚拟形象", "unsupported": "不支持", "simple_bool": "Bool",
        "binary_axes": "二进制", "split_axes": "分离轴", "derived": "v2",
        "OPEN": "睁开", "CLOSING": "闭合中", "CLOSED": "闭合", "OPENING": "睁开中",
        "BLINK": "眨眼", "PARTIAL": "半开", "CLOSING_FAST": "快速闭合", "CLOSING_SLOW": "缓慢闭合",
    },
    "ja": {
        "title": "PANDORA · まばたきモニター", "click": "クリックを無視",
        "click_tip": "クリックをVRChatへ通します。黄色の復帰タブまたはF9で操作を戻せます。",
        "rescue_title": "Pandoraモニターを復帰", "rescue": "モニターを復帰 · F9",
        "rescue_tip": "クリック透過を解除してモニター操作を戻します",
        "raw_legend": "正規化RAW", "interpreted_legend": "判定値", "output_legend": "OSC出力",
        "left": "左", "right": "右", "last": "最後", "pending": "確認待ち",
        "waiting": "データ待機中", "no_profile": "プロファイルなし", "opacity": "不透明度",
        "waiting_avatar": "アバター待機中", "unsupported": "未対応", "simple_bool": "Bool",
        "binary_axes": "バイナリ", "split_axes": "分割軸", "derived": "v2",
        "OPEN": "開", "CLOSING": "閉じ中", "CLOSED": "閉", "OPENING": "開き中",
        "BLINK": "まばたき", "PARTIAL": "半開き", "CLOSING_FAST": "素早く閉じ中", "CLOSING_SLOW": "ゆっくり閉じ中",
    },
    "de": {
        "title": "PANDORA · BLINZELMONITOR", "click": "Mausklicks ignorieren",
        "click_tip": "Klicks gehen durch das Fenster zu VRChat. Mit F9 bekommst du die Bedienung zurück.",
        "rescue_title": "Pandora-Monitor wiederherstellen", "rescue": "MONITOR ZURÜCKHOLEN · F9",
        "rescue_tip": "Deaktiviert Klick-Durchleitung und gibt die Bedienung zurück",
        "raw_legend": "ROHWERT", "interpreted_legend": "ERKANNT", "output_legend": "AUSGABE",
        "left": "LINKS", "right": "RECHTS", "last": "zuletzt", "pending": "PRÜFUNG",
        "waiting": "warte auf Daten", "no_profile": "Classic", "opacity": "Deckkraft",
        "waiting_avatar": "warte auf Avatar", "unsupported": "nicht unterstützt", "simple_bool": "Bool",
        "binary_axes": "binär", "split_axes": "Achsen", "derived": "v2",
        "OPEN": "OFFEN", "CLOSING": "SCHLIESST", "CLOSED": "GESCHLOSSEN", "OPENING": "ÖFFNET",
        "BLINK": "BLINZELN", "PARTIAL": "TEILWEISE", "CLOSING_FAST": "SCHNELL SCHLIESSEND", "CLOSING_SLOW": "LANGSAM SCHLIESSEND",
    },
}


class BlinkMonitorRescueHandle(QWidget):
    """Separate clickable handle so click-through can never trap the user."""

    def __init__(self, monitor):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.monitor = monitor
        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 6, 7, 6)
        self.button = QPushButton()
        self.button.clicked.connect(self.recover)
        self.button.setStyleSheet(
            "QPushButton{font-size:10px;font-weight:900;color:#071015;"
            "background:#ffd166;border:2px solid #ffffff;border-radius:7px;padding:7px 12px;}"
            "QPushButton:hover{background:#ffffff;border-color:#ffd166;}"
        )
        layout.addWidget(self.button)
        self.setStyleSheet("background:#10151c;border:1px solid #ffd166;border-radius:8px;")
        self.apply_language()

    def apply_language(self):
        self.setWindowTitle(self.monitor.tr("rescue_title"))
        self.button.setText(self.monitor.tr("rescue"))
        self.button.setToolTip(self.monitor.tr("rescue_tip"))
        self.adjustSize()

    def recover(self):
        self.monitor.set_click_through(False)
        self.monitor.show()
        self.monitor.raise_()
        self.monitor.activateWindow()

    def show_near_monitor(self):
        self.adjustSize()
        frame = self.monitor.frameGeometry()
        self.move(QPoint(max(0, frame.right() - self.width()), max(0, frame.top() - self.height() - 5)))
        self.show()
        self.raise_()


class BlinkMonitorWindow(QWidget):
    """Compact always-on-top raw/interpreted/OSC blink monitor."""

    def __init__(self, pandora_app, parent=None):
        super().__init__(parent, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.app = pandora_app
        self.language = getattr(pandora_app, "current_language", "en")
        self._click_through = False
        self._drag_offset = None
        self.setObjectName("blinkMonitor")
        self.setMinimumWidth(430)
        self.setMaximumWidth(610)
        self.setWindowOpacity(0.94)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(7)

        header = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet(f"color:{TEXT_COLOR}; font-weight:800; font-size:12px;")
        self.click_check = QCheckBox()
        self.click_check.setStyleSheet(f"color:{MUTED_COLOR};")
        self.click_check.toggled.connect(self.set_click_through)
        self.close_button = QPushButton("×")
        self.close_button.setFixedSize(24, 24)
        self.close_button.clicked.connect(self.hide)
        self.close_button.setStyleSheet(
            f"QPushButton{{color:{TEXT_COLOR};background:#2a3039;border:1px solid {BORDER_COLOR};border-radius:5px;}}"
            "QPushButton:hover{background:#3a414c;}"
        )
        header.addWidget(self.title, 1)
        header.addWidget(self.click_check)
        header.addWidget(self.close_button)
        root.addLayout(header)

        self.legend = QLabel()
        self.legend.setStyleSheet(f"color:{MUTED_COLOR}; font-size:10px;")
        root.addWidget(self.legend)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.addWidget(self._header_label(""), 0, 0)
        self.raw_header = self._header_label("RAW")
        self.interpreted_header = self._header_label("INTERP.")
        self.osc_header = self._header_label("OSC")
        grid.addWidget(self.raw_header, 0, 1)
        grid.addWidget(self.interpreted_header, 0, 2)
        grid.addWidget(self.osc_header, 0, 3)

        self.side_labels = {}
        self.bars = {}
        for row, side in enumerate(("left", "right"), start=1):
            side_label = QLabel()
            side_label.setStyleSheet(f"color:{TEXT_COLOR}; font-weight:800;")
            self.side_labels[side] = side_label
            grid.addWidget(side_label, row, 0)
            raw, interpreted, output = self._bar(RAW_COLOR), self._bar(INTERPRETED_COLOR), self._bar(OUTPUT_COLOR)
            grid.addWidget(raw, row, 1); grid.addWidget(interpreted, row, 2); grid.addWidget(output, row, 3)
            self.bars[side] = (raw, interpreted, output)
        root.addLayout(grid)

        self.state_label = QLabel()
        self.state_label.setStyleSheet(f"color:{TEXT_COLOR}; font-weight:700; font-family:Consolas;")
        self.state_label.setWordWrap(True)
        root.addWidget(self.state_label)
        self.profile_label = QLabel()
        self.profile_label.setStyleSheet(f"color:{MUTED_COLOR}; font-family:Consolas; font-size:10px;")
        self.profile_label.setWordWrap(True)
        root.addWidget(self.profile_label)
        self.metrics_label = QLabel("FPS —/— · Lat —/— ms · OSC — Hz")
        self.metrics_label.setStyleSheet(f"color:{MUTED_COLOR}; font-family:Consolas; font-size:10px;")
        root.addWidget(self.metrics_label)
        self.adapter_label = QLabel()
        self.adapter_label.setStyleSheet(f"color:{OUTPUT_COLOR}; font-family:Consolas; font-size:10px;")
        self.adapter_label.setWordWrap(True)
        root.addWidget(self.adapter_label)

        opacity_row = QHBoxLayout()
        self.opacity_label = QLabel()
        self.opacity_label.setStyleSheet(f"color:{MUTED_COLOR};")
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(55, 100)
        self.opacity_slider.setValue(94)
        self.opacity_slider.valueChanged.connect(lambda value: self.setWindowOpacity(value / 100.0))
        opacity_row.addWidget(self.opacity_label)
        opacity_row.addWidget(self.opacity_slider, 1)
        root.addLayout(opacity_row)

        self.setStyleSheet(
            f"QWidget#blinkMonitor{{background:{PANEL_COLOR};border:1px solid {BORDER_COLOR};border-radius:10px;}}"
        )
        self.rescue_handle = BlinkMonitorRescueHandle(self)
        self.set_language(self.language)

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

    def tr(self, key: str) -> str:
        table = COPY.get(self.language, COPY["en"])
        return table.get(key, COPY["en"].get(key, key))

    def apply_theme(self, _theme_name=None) -> None:
        # The compact monitor intentionally keeps its high-contrast diagnostic
        # palette; this hook only makes it compatible with New Horizons.
        self.update()

    def set_language(self, language: str) -> None:
        self.language = language if language in COPY else "en"
        self.setWindowTitle(self.tr("title"))
        self.title.setText(self.tr("title"))
        self.click_check.setText(self.tr("click"))
        self.click_check.setToolTip(self.tr("click_tip"))
        self.legend.setText(
            f"<span style='color:{RAW_COLOR}'>■ {self.tr('raw_legend')}</span>   "
            f"<span style='color:{INTERPRETED_COLOR}'>■ {self.tr('interpreted_legend')}</span>   "
            f"<span style='color:{OUTPUT_COLOR}'>■ {self.tr('output_legend')}</span>"
        )
        self.side_labels["left"].setText(self.tr("left"))
        self.side_labels["right"].setText(self.tr("right"))
        self.opacity_label.setText(self.tr("opacity"))
        self.rescue_handle.apply_language()
        self.refresh()

    @staticmethod
    def _header_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet(f"color:{MUTED_COLOR};font-size:9px;font-weight:700;")
        return label

    @staticmethod
    def _bar(color: str) -> QProgressBar:
        bar = QProgressBar()
        bar.setRange(0, 1000); bar.setValue(0); bar.setTextVisible(False)
        bar.setFixedHeight(14); bar.setMinimumWidth(92)
        bar.setStyleSheet(
            f"QProgressBar{{background:{TRACK_COLOR};border:1px solid #343c47;border-radius:5px;}}"
            f"QProgressBar::chunk{{background:{color};border-radius:4px;}}"
        )
        return bar

    def set_click_through(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self._click_through = enabled
        if self.click_check.isChecked() != enabled:
            self.click_check.blockSignals(True); self.click_check.setChecked(enabled); self.click_check.blockSignals(False)
        try:
            self.setWindowFlag(Qt.WindowTransparentForInput, enabled)
            self.show()
            if enabled:
                self.rescue_handle.show_near_monitor()
            else:
                self.rescue_handle.hide(); self.raise_()
        except Exception:
            self._click_through = False
            self.rescue_handle.hide()

    def _notify_visibility(self):
        callback = getattr(self.app, "refresh_auxiliary_window_buttons", None)
        if callable(callback):
            callback()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        if self._click_through:
            self.rescue_handle.show_near_monitor()
        self._notify_visibility()

    def hideEvent(self, event):
        self.rescue_handle.hide()
        super().hideEvent(event)
        self._notify_visibility()

    def closeEvent(self, event):
        self.hide()
        event.ignore()

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._click_through and self.rescue_handle.isVisible():
            self.rescue_handle.show_near_monitor()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._click_through:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton and not self._click_through:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    @staticmethod
    def _to_bar(value) -> int:
        try:
            return int(max(0.0, min(1.0, float(value))) * 1000.0)
        except Exception:
            return 0

    def _profile_text(self, eye_panel, raw_value):
        raw_text = "—" if raw_value is None else f"{float(raw_value):.3f}"
        if eye_panel is None:
            return f"RAW {raw_text}"
        confidence = float(getattr(eye_panel, "current_confidence", 0.0) or 0.0)
        phase = str(getattr(eye_panel, "classic_blink_phase", "OPEN"))
        return f"Classic RAW {raw_text} · {LOCALIZED[self.language]['diag_quality']} {confidence:.2f} · {phase_label(self.language,phase)}"

    def _phase(self, value) -> str:
        key = str(value or "OPEN").upper()
        return self.tr(key)

    def refresh(self) -> None:
        engine = getattr(self.app, "blink_engine", None)
        if engine is None:
            self.state_label.setText(self.tr("waiting"))
            return
        try:
            blink = engine.snapshot()
            diagnostic = self.app.diagnostic_snapshot()
        except Exception:
            return

        phases, kinds = [], []
        for side in ("left", "right"):
            eye = blink.get("eyes", {}).get(side, {})
            raw = float(eye.get("raw", 0.0))
            interpreted = max(float(eye.get("trigger_score", 0.0)), min(1.0, float(eye.get("evidence", 0.0))))
            output = float(eye.get("output", 0.0))
            for bar, value in zip(self.bars[side], (raw, interpreted, output)):
                bar.setValue(self._to_bar(value))
            phases.append(self._phase(eye.get("phase", "OPEN")))
            kind = str(eye.get("event_kind", "none"))
            if kind != "none":
                kinds.append(f"{self.tr(side)} · {phase_label(self.language,kind)}")

        detail = " / ".join(phases)
        if kinds:
            detail += " · " + " ".join(kinds)
        pending_l = bool(blink.get("eyes", {}).get("left", {}).get("pending", False))
        pending_r = bool(blink.get("eyes", {}).get("right", {}).get("pending", False))
        if pending_l or pending_r:
            detail += f" · {self.tr('pending')} {LOCALIZED[self.language]['sim_left'] if pending_l else ''}{LOCALIZED[self.language]['sim_right'] if pending_r else ''}"
        self.state_label.setText(f"{detail} · {self.tr('last')}: {phase_label(self.language, blink.get('last_event_kind', 'none'))}")

        eyes = diagnostic.get("eyes", {})
        left, right = eyes.get("left", {}), eyes.get("right", {})
        osc = diagnostic.get("osc", {})
        self.profile_label.setText(
            f"{self.tr('left')} " + self._profile_text(getattr(self.app, "left_eye", None), left.get("classic_blink_closure", left.get("closure")))
            + "\n" + f"{self.tr('right')} " + self._profile_text(getattr(self.app, "right_eye", None), right.get("classic_blink_closure", right.get("closure")))
        )
        self.metrics_label.setText(
            "FPS {}/{} · Classic {}/{} Hz · OSC {} Hz".format(
                int(left.get("fps", 0)), int(right.get("fps", 0)),
                int(left.get("tracking_hz", 0)), int(right.get("tracking_hz", 0)),
                int(osc.get("hz", 0)),
            )
        )
        avatar = getattr(self.app, "osc_avatar_info", {}) or {}
        rules = avatar.get("adapter_rules", {}) or {}
        profile = avatar.get("profile_name") or self.tr("waiting_avatar")
        self.adapter_label.setText(
            "OSC {} · {:.0%} · {} {} · {} {} · {} {} · {} {} · {} {}".format(
                profile, float(avatar.get("adapter_confidence", 0.0) or 0.0),
                self.tr("derived"), len(rules.get("derived_routes", []) or []),
                self.tr("simple_bool"), len(rules.get("boolean_routes", []) or []),
                self.tr("binary_axes"), len(rules.get("quantized_routes", []) or []),
                self.tr("split_axes"), len(rules.get("split_routes", []) or []),
                self.tr("unsupported"), len(rules.get("unsupported_v2", []) or []),
            )
        )
