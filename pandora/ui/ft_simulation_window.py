"""Developer FT simulator: readable IVY demo plus deterministic stress benchmark."""
from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from pandora.ui.release_text import LOCALIZED, phase_label
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QProgressBar, QVBoxLayout,
)

COPY = {
    "de": {
        "window":"Pandora · Simulation", "title":"GESICHTSTRACKING SIMULIEREN",
        "subtitle":"Der visuelle Test zeigt die Bewegungen langsam. Der Benchmark prüft Blinzeln und Signalverlust.",
        "stopped":"Angehalten", "waiting":"Bereit", "loop":"Sequenz wiederholen",
        "visual":"IVY · VISUELLER TEST", "start":"FT-BENCHMARK", "stop":"SIMULATION BEENDEN",
        "state":"Status", "active":"AKTIV", "inactive":"GESTOPPT", "input":"SIMULIERTE EINGABE",
        "output":"PANDORA-AUSGABE", "raw_close":"Rohwert L/R", "close":"Lidschluss L/R",
        "last":"Zuletzt", "disparity":"Abweichung", "ivy":"GESICHTSKANÄLE",
        "mode":"Modus", "visual_mode":"IVY-Test", "benchmark_mode":"Technischer Benchmark",
    },
    "es": {
        "window": "Pandora · Simulación FT", "title": "SIMULACIÓN DE SEGUIMIENTO FACIAL",
        "subtitle": "Prueba IVY ejecuta una secuencia lenta y legible. Benchmark completo conserva la prueba de estrés del seguimiento, parpadeos y recuperación.",
        "stopped": "Estado: detenida", "waiting": "Esperando una ejecución…", "loop": "Repetir secuencia",
        "visual": "PROBAR IVY · SECUENCIA VISUAL", "start": "BENCHMARK FT COMPLETO", "stop": "DETENER SIMULACIÓN", "state": "Estado",
        "active": "ACTIVA", "inactive": "DETENIDA", "input": "ENTRADA SIMULADA", "output": "SALIDA CANÓNICA PANDORA",
        "raw_close": "Cierre RAW I/D", "close": "Cierre I/D", "last": "último", "disparity": "disparidad visible", "ivy": "CANALES FACIALES",
        "mode": "Modo", "visual_mode": "Prueba visual IVY", "benchmark_mode": "Benchmark técnico",
    },
    "en": {
        "window": "Pandora · FT simulation", "title": "FACIAL TRACKING SIMULATION",
        "subtitle": "IVY Test runs a slow readable sequence. Full Benchmark preserves the tracking, blink and recovery stress test.",
        "stopped": "State: stopped", "waiting": "Waiting for a run…", "loop": "Repeat sequence",
        "visual": "TEST IVY · VISUAL SEQUENCE", "start": "FULL FT BENCHMARK", "stop": "STOP SIMULATION", "state": "State",
        "active": "ACTIVE", "inactive": "STOPPED", "input": "SIMULATED INPUT", "output": "PANDORA CANONICAL OUTPUT",
        "raw_close": "RAW closure L/R", "close": "Closure L/R", "last": "last", "disparity": "visible disparity", "ivy": "FACE CHANNELS",
        "mode": "Mode", "visual_mode": "IVY visual test", "benchmark_mode": "Technical benchmark",
    },
    "zh": {
        "window": "Pandora · 面部追踪模拟", "title": "面部追踪模拟",
        "subtitle": "IVY 测试使用缓慢清晰的动作序列；完整基准测试保留追踪、眨眼与恢复压力测试。",
        "stopped": "状态：已停止", "waiting": "等待运行…", "loop": "重复序列",
        "visual": "测试 IVY · 可视序列", "start": "完整 FT 基准测试", "stop": "停止模拟", "state": "状态", "active": "运行中", "inactive": "已停止",
        "input": "模拟输入", "output": "PANDORA 标准输出", "raw_close": "原始闭眼 左/右", "close": "闭眼 左/右", "last": "最近", "disparity": "可见差异", "ivy": "面部通道",
        "mode": "模式", "visual_mode": "IVY 可视测试", "benchmark_mode": "技术基准测试",
    },
    "ja": {
        "window": "Pandora · FTシミュレーション", "title": "フェイストラッキングシミュレーション",
        "subtitle": "IVYテストは見やすい低速シーケンス、フルベンチマークはトラッキング・まばたき・復帰のストレステストです。",
        "stopped": "状態：停止中", "waiting": "実行待機中…", "loop": "シーケンスを繰り返す",
        "visual": "IVYテスト · ビジュアル", "start": "FTフルベンチマーク", "stop": "シミュレーションを停止", "state": "状態",
        "active": "実行中", "inactive": "停止中", "input": "シミュレーション入力", "output": "PANDORA 正規化出力",
        "raw_close": "RAW閉眼 左/右", "close": "閉眼 左/右", "last": "最後", "disparity": "表示上の左右差", "ivy": "顔チャンネル",
        "mode": "モード", "visual_mode": "IVYビジュアルテスト", "benchmark_mode": "技術ベンチマーク",
    },
}


for lang,labels in {
    "es": ("Enviar simulación a VRChat por OSC", "OSC · Simulación", "SECUENCIA VISUAL",
           "La secuencia visual mueve los ojos y la boca lentamente. El benchmark incluye parpadeos y pérdidas de señal."),
    "en": ("Send simulation to VRChat via OSC", "OSC · Simulation", "VISUAL SEQUENCE",
           "The visual sequence moves eyes and mouth slowly. The benchmark includes blinks and signal loss."),
    "zh": ("通过 OSC 向 VRChat 发送模拟数据", "OSC · 模拟", "可视序列",
           "可视序列缓慢演示眼睛和嘴部动作。基准测试包括眨眼和信号丢失。"),
    "ja": ("シミュレーションを OSC で VRChat に送信", "OSC · シミュレーション", "動作テスト",
           "動作テストでは目と口をゆっくり動かします。ベンチマークはまばたきと信号の途切れも再現します。"),
    "de": ("Simulation per OSC an VRChat senden", "OSC · Simulation", "VISUELLER TEST",
           "Der visuelle Test bewegt Augen und Mund langsam. Der Benchmark prüft auch Blinzeln und Signalverlust.")
}.items():
    COPY.setdefault(lang,{}).update(zip(("sim_send","sim_sending","sequence","sim_help"),labels))


class FTSimulationWindow(QDialog):
    def __init__(self, app, parent=None) -> None:
        super().__init__(parent)
        self.app = app
        self.language = getattr(app, "current_language", "en")
        self.resize(720, 465)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        self.title_label = QLabel(); self.title_label.setObjectName("pageTitle")
        self.subtitle_label = QLabel(); self.subtitle_label.setWordWrap(True); self.subtitle_label.setObjectName("pageSubtitle")
        self.phase_label = QLabel(); self.phase_label.setObjectName("statusBar"); self.phase_label.setWordWrap(True)
        self.metrics_label = QLabel(); self.metrics_label.setObjectName("statusBar"); self.metrics_label.setWordWrap(True)
        self.metrics_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.progress = QProgressBar(); self.progress.setRange(0, 1000)
        self.loop_check = QCheckBox()
        self.send_check = QCheckBox()
        self.visual_button = QPushButton()
        self.start_button = QPushButton()
        self.stop_button = QPushButton()
        self.visual_button.clicked.connect(
            lambda: self.app.start_ft_simulation(self.loop_check.isChecked(), mode="visual")
        )
        self.start_button.clicked.connect(
            lambda: self.app.start_ft_simulation(self.loop_check.isChecked(), mode="benchmark")
        )
        self.stop_button.clicked.connect(self.app.stop_ft_simulation)
        first_row = QHBoxLayout(); first_row.addWidget(self.visual_button); first_row.addWidget(self.start_button)
        second_row = QHBoxLayout(); second_row.addWidget(self.send_check); second_row.addStretch(1); second_row.addWidget(self.stop_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.title_label); layout.addWidget(self.subtitle_label); layout.addWidget(self.phase_label)
        layout.addWidget(self.progress); layout.addWidget(self.loop_check); layout.addLayout(first_row); layout.addLayout(second_row)
        layout.addWidget(self.metrics_label, 1)
        self.set_language(self.language)

        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh)

    def tr(self, key: str) -> str:
        table = COPY.get(self.language, COPY["en"])
        return table.get(key, COPY["en"].get(key, key))

    def set_language(self, language: str) -> None:
        self.language = language if language in COPY else "en"
        self.setWindowTitle(self.tr("window")); self.title_label.setText(self.tr("title")); self.subtitle_label.setText(self.tr("subtitle"))
        self.loop_check.setText(self.tr("loop")); self.visual_button.setText(self.tr("visual")); self.start_button.setText(self.tr("start")); self.stop_button.setText(self.tr("stop"))
        self.phase_label.setText(self.tr("stopped"))
        self.send_check.setText(self.tr("sim_send"))
        self._sync_system()
        if not getattr(getattr(self.app, "ft_simulator", None), "running", False):
            self.metrics_label.setText(self.tr("waiting"))
        self.refresh()

    def _sync_system(self):
        self.trinity=self.app.camera_system=="trinity"
        self.send_check.setVisible(self.trinity)
        self.visual_button.setText(self.tr("sequence" if self.trinity else "visual"))
        self.subtitle_label.setText(self.tr("sim_help" if self.trinity else "subtitle"))

    def _notify_visibility(self) -> None:
        callback = getattr(self.app, "refresh_auxiliary_window_buttons", None)
        if callable(callback): callback()

    def showEvent(self, event) -> None:
        self.refresh()
        self.timer.start(50)
        super().showEvent(event); self._notify_visibility()

    def hideEvent(self, event) -> None:
        self.timer.stop()
        if self.trinity and self.app.ft_simulator.running:
            self.app.stop_ft_simulation()
        self.send_check.setChecked(False)
        super().hideEvent(event); self._notify_visibility()

    def closeEvent(self, event) -> None:
        self.hide(); event.ignore()

    def refresh(self) -> None:
        if self.trinity!=(self.app.camera_system=="trinity"):
            self.send_check.setChecked(False)
            self._sync_system()
        enabled=not self.app.simulation_blocked()
        for control in (self.send_check,self.visual_button,self.start_button):
            if control.isEnabled()!=enabled:
                control.setEnabled(enabled)
        sim = getattr(self.app, "ft_simulator", None)
        if sim is None: return
        snapshot = sim.snapshot()
        elapsed = float(snapshot.get("elapsed", 0.0)); total = max(0.001, float(snapshot.get("total_seconds", 1.0)))
        self.progress.setValue(int(max(0.0, min(1.0, elapsed / total)) * 1000))
        running = bool(snapshot.get("running")); mode = str(snapshot.get("mode", "benchmark"))
        mode_text = self.tr("sequence" if self.trinity else "visual_mode") if mode == "visual" else self.tr("benchmark_mode")
        names = LOCALIZED[self.language]
        left, right = names["sim_left"], names["sim_right"]
        gaze, jaw = names["sim_gaze"], names["sim_jaw"]
        smile, puff = names["sim_smile"], names["sim_puff"]
        self.phase_label.setText(
            f"{self.tr('mode')}: {mode_text} · {self.tr('state')}: {phase_label(self.language, snapshot.get('phase', '—'))} · "
            f"{elapsed:05.2f}/{total:.0f} s · {self.tr('active') if running else self.tr('inactive')}"
        )
        output = dict(getattr(self.app, "osc_snapshot", {}) or {})
        mouth = (
            dict(self.app.effective_mouth_snapshot() or {})
            if hasattr(self.app, "effective_mouth_snapshot") else {}
        )
        blink_engine = getattr(self.app, "blink_engine", None); blink = blink_engine.snapshot() if blink_engine is not None else {}; eyes = blink.get("eyes", {})
        stage = getattr(getattr(self.app, "eye_avatar", None), "live2d_stage", None)
        ivy_debug = stage.face_debug_snapshot() if stage is not None and hasattr(stage, "face_debug_snapshot") else {}
        self.metrics_label.setText(
            f"{self.tr('input')}\n"
            f"{gaze} {left} {snapshot.get('left_x', 0.0):+.2f}/{snapshot.get('left_y', 0.0):+.2f} · {gaze} {right} {snapshot.get('right_x', 0.0):+.2f}/{snapshot.get('right_y', 0.0):+.2f}\n"
            f"{self.tr('raw_close')} {snapshot.get('left_closure', 0.0):.2f} / {snapshot.get('right_closure', 0.0):.2f}\n"
            f"{self.tr('ivy')} · {jaw} {snapshot.get('jaw_open', 0.0):.2f} · {smile} {left}/{right} {snapshot.get('smile_left', 0.0):.2f}/{snapshot.get('smile_right', 0.0):.2f} · {puff} {left}/{right} {snapshot.get('cheek_puff_left', 0.0):.2f}/{snapshot.get('cheek_puff_right', 0.0):.2f}\n\n"
            f"{self.tr('output')}\n"
            f"{gaze} {left} {output.get('left_x', 0.0):+.2f}/{output.get('left_y', 0.0):+.2f} · {right} {output.get('right_x', 0.0):+.2f}/{output.get('right_y', 0.0):+.2f}\n"
            f"{self.tr('close')} {output.get('left_closure', 0.0):.2f} / {output.get('right_closure', 0.0):.2f} · IVY · {names['sim_eyes']} {ivy_debug.get('ivy_eye_left', 1.0):.2f}/{ivy_debug.get('ivy_eye_right', 1.0):.2f}\n"
            f"{jaw} {mouth.get('jaw_open', 0.0):.2f} · {smile} {left}/{right} {mouth.get('smile_left', 0.0):.2f}/{mouth.get('smile_right', 0.0):.2f} · {puff} {left}/{right} {mouth.get('cheek_puff_left', 0.0):.2f}/{mouth.get('cheek_puff_right', 0.0):.2f}\n"
            f"{names['sim_blink']} {left} {phase_label(self.language, eyes.get('left', {}).get('phase', '—'))} · {right} {phase_label(self.language, eyes.get('right', {}).get('phase', '—'))} · {self.tr('last')} {phase_label(self.language, blink.get('last_event_kind', 'none'))}\n"
            f"OSC {getattr(self.app, 'osc_packets_per_second', 0)} Hz · {self.tr('disparity')} {abs(float(output.get('left_x', 0.0)) - float(output.get('right_x', 0.0))):.3f}"
        )
