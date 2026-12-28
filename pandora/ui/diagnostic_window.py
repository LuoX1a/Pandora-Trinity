from __future__ import annotations
from pandora.ui.release_text import LOCALIZED, phase_label

import time
from pathlib import Path
from typing import Callable, Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)

from pandora.diagnostics import DiagnosticSession, set_active_session

# Consent is scoped to a single manual marker and never persisted.
SNAPSHOT_LABEL = {
    "es": "Adjuntar fotos de ojos y boca a la próxima marca y al ZIP local",
    "en": "Include eye and mouth images with the next marker and in the local ZIP",
    "de": "Augen- und Mundbilder zur nächsten Markierung und zur lokalen ZIP hinzufügen",
    "ja": "次の記録とローカル ZIP に目と口の画像を含める",
    "zh": "在下一次标记和本地 ZIP 中包含眼睛和嘴部图像",
}

COPY = {
    'de': {'window': 'Pandora · Diagnose',
     'stopped': 'Diagnose gestoppt',
     'placeholder': 'Was ist dir gerade aufgefallen?',
     'start': 'NEUE AUFZEICHNUNG',
     'mark': 'PROBLEM MARKIEREN · F8',
     'export': 'DIAGNOSE ALS ZIP EXPORTIEREN',
     'top': 'Immer im Vordergrund',
     'recording': '● Diagnose läuft',
     'temporary': 'Temporäre Sitzung',
     'problem': 'Beobachtetes Problem',
     'saved': '⚑ Markierung {id:02d} gespeichert · {text}',
     'exported': '✓ Diagnose exportiert',
     'read_error': 'Status nicht lesbar · {error}',
     'time': 'Zeit',
     'tab': 'Tab',
     'calibration': 'Kalibrierung',
     'active': 'aktiv',
     'phase': 'Phase',
     'samples': 'Messwerte L/R',
     'left_eye': 'LINKES AUGE',
     'right_eye': 'RECHTES AUGE',
     'pupil': 'Pupille',
     'detector': 'Detektor',
     'candidates': 'Kandidaten',
     'score': 'Wert',
     'lost': 'verloren',
     'gaze': 'Blick',
     'closure': 'Lidschluss',
     'no_error': 'kein Fehler',
     'face': 'GESICHTSTRACKING',
     'confidence': 'Konfidenz',
     'reliability': 'Zuverlässigkeit',
     'provider': 'Anbieter',
     'expressions': 'Ausdrücke',
     'osc': 'OSC / VRCHAT-AUSGABE',
     'send': 'Senden',
     'packets': 'Pakete',
     'avatar': 'Avatar',
     'not_detected': 'nicht erkannt',
     'eyes': 'Augen',
     'mouth': 'Mund',
     'instruction': 'Die Aufzeichnung beginnt beim Öffnen dieses Fensters. Mit F8 markierst du ein '
                    'Problem.'},
    "es": {
        "window": "Pandora · Panel de diagnóstico", "stopped": "Diagnóstico detenido",
        "placeholder": "Describe brevemente lo que acabas de notar", "start": "NUEVO TRACE",
        "mark": "MARCAR PROBLEMA · F8", "export": "EXPORTAR TRACE ZIP", "top": "Mantener siempre visible",
        "recording": "● Grabando diagnóstico estructurado", "temporary": "Sesión temporal",
        "problem": "Problema observado", "saved": "⚑ Marca {id:02d} guardada · {text}",
        "exported": "✓ Diagnóstico exportado", "read_error": "No fue posible leer el estado: {error}",
        "time": "Tiempo", "tab": "pestaña", "calibration": "Calibración", "active": "activa", "phase": "fase",
        "samples": "muestras L/R", "left_eye": "OJO IZQUIERDO", "right_eye": "OJO DERECHO",
        "pupil": "Pupila", "detector": "Detector", "candidates": "candidatos", "score": "score",
        "lost": "perdidos", "gaze": "Mirada", "closure": "cierre", "no_error": "sin error",
        "face": "TRACKING FACIAL", "confidence": "conf", "reliability": "fiabilidad", "provider": "proveedor",
        "expressions": "Expresiones", "osc": "SALIDA OSC / VRCHAT", "send": "envío", "packets": "paquetes",
        "avatar": "Avatar", "not_detected": "no detectado", "eyes": "ojos", "mouth": "boca",
        "instruction": "El diagnóstico se graba sólo cuando abres este panel. Pulsa MARCAR PROBLEMA si ves un fallo.",
    },
    "en": {
        "window": "Pandora · Diagnostics panel", "stopped": "Diagnostics stopped",
        "placeholder": "Briefly describe what you just noticed", "start": "NEW TRACE",
        "mark": "MARK PROBLEM · F8", "export": "EXPORT TRACE ZIP", "top": "Always keep visible",
        "recording": "● Recording structured diagnostics", "temporary": "Temporary session",
        "problem": "Observed problem", "saved": "⚑ Marker {id:02d} saved · {text}",
        "exported": "✓ Diagnostics exported", "read_error": "Could not read state: {error}",
        "time": "Time", "tab": "tab", "calibration": "Calibration", "active": "active", "phase": "phase",
        "samples": "L/R samples", "left_eye": "LEFT EYE", "right_eye": "RIGHT EYE",
        "pupil": "Pupil", "detector": "Detector", "candidates": "candidates", "score": "score",
        "lost": "lost", "gaze": "Gaze", "closure": "closure", "no_error": "no error",
        "face": "FACIAL TRACKING", "confidence": "conf", "reliability": "reliability", "provider": "provider",
        "expressions": "Expressions", "osc": "OSC / VRCHAT OUTPUT", "send": "send", "packets": "packets",
        "avatar": "Avatar", "not_detected": "not detected", "eyes": "eyes", "mouth": "mouth",
        "instruction": "Tracing starts only when this panel is opened. MARK PROBLEM when needed.",
    },
    "zh": {
        "window": "Pandora · 诊断面板", "stopped": "诊断已停止", "placeholder": "简要描述刚才发现的问题",
        "start": "开始诊断", "mark": "标记问题 · F8", "export": "停止并导出 ZIP", "top": "始终置顶",
        "recording": "● 正在记录结构化诊断", "temporary": "临时会话", "problem": "观察到的问题",
        "saved": "⚑ 标记 {id:02d} 已保存 · {text}", "exported": "✓ 诊断已导出",
        "read_error": "无法读取状态：{error}", "time": "时间", "tab": "标签页", "calibration": "校准",
        "active": "活动", "phase": "阶段", "samples": "左右样本", "left_eye": "左眼", "right_eye": "右眼",
        "pupil": "瞳孔", "detector": "检测器", "candidates": "候选", "score": "得分", "lost": "丢失",
        "gaze": "视线", "closure": "闭眼", "no_error": "无错误", "face": "面部追踪",
        "confidence": "置信度", "reliability": "可靠性", "provider": "提供器", "expressions": "表情",
        "osc": "OSC / VRCHAT 输出", "send": "发送", "packets": "数据包", "avatar": "虚拟形象",
        "not_detected": "未检测到", "eyes": "眼睛", "mouth": "嘴部",
        "instruction": "出现问题时立即按“标记问题”，然后上传 ZIP 和录像。",
    },
    "ja": {
        "window": "Pandora · 診断パネル", "stopped": "診断停止中", "placeholder": "気づいた問題を短く記入してください",
        "start": "診断を開始", "mark": "問題を記録 · F8", "export": "停止してZIPを出力", "top": "常に手前に表示",
        "recording": "● 構造化診断を記録中", "temporary": "一時セッション", "problem": "確認した問題",
        "saved": "⚑ マーカー {id:02d} を保存 · {text}", "exported": "✓ 診断を出力しました",
        "read_error": "状態を読み取れません：{error}", "time": "時刻", "tab": "タブ", "calibration": "キャリブレーション",
        "active": "実行中", "phase": "段階", "samples": "左右サンプル", "left_eye": "左目", "right_eye": "右目",
        "pupil": "瞳孔", "detector": "検出器", "candidates": "候補", "score": "スコア", "lost": "ロスト",
        "gaze": "視線", "closure": "閉眼", "no_error": "エラーなし", "face": "フェイストラッキング",
        "confidence": "信頼度", "reliability": "安定度", "provider": "プロバイダー", "expressions": "表情",
        "osc": "OSC / VRCHAT 出力", "send": "送信", "packets": "パケット", "avatar": "アバター",
        "not_detected": "未検出", "eyes": "目", "mouth": "口",
        "instruction": "不具合が見えた瞬間に「問題を記録」を押し、ZIPと録画をアップロードしてください。",
    },
}


class DiagnosticWindow(QDialog):
    """Always-on-top diagnostic panel and structured session recorder."""

    def __init__(
        self,
        app_version: str,
        snapshot_provider: Callable[[], dict[str, Any]],
        image_provider: Callable[[], dict[str, Any]],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.parent_app = parent
        self.language = getattr(parent, "current_language", "en")
        self.snapshot_provider = snapshot_provider
        self.image_provider = image_provider
        self.session = DiagnosticSession(app_version)
        self.latest_snapshot: dict[str, Any] = {}
        self.resize(660, 720)
        self.setWindowFlag(Qt.Window, True)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

        self.state_label = QLabel()
        self.state_label.setStyleSheet("font-weight:700; padding:8px;")
        self.live_text = QPlainTextEdit()
        self.live_text.setReadOnly(True)
        self.live_text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.live_text.setStyleSheet("font-family:Consolas; font-size:11px;")
        self.note_input = QLineEdit()
        self.start_button = QPushButton()
        self.include_images_once = QCheckBox()
        self.mark_button = QPushButton()
        self.export_button = QPushButton()
        self.always_on_top = QCheckBox()
        self.always_on_top.setChecked(True)
        self.path_label = QLabel("")
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.start_button.clicked.connect(self.start_session)
        self.mark_button.clicked.connect(self.mark_problem)
        self.export_button.clicked.connect(self.stop_and_export)
        self.always_on_top.toggled.connect(self._toggle_topmost)

        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button); buttons.addWidget(self.mark_button); buttons.addWidget(self.export_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.state_label); layout.addLayout(buttons); layout.addWidget(self.always_on_top)
        layout.addWidget(self.include_images_once)
        layout.addWidget(self.note_input); layout.addWidget(self.live_text, 1); layout.addWidget(self.path_label)

        self.set_language(self.language)
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.refresh_snapshot)
        self.timer.start()

        # 1.5.4: diagnostics are opt-in. The old always-on SessionTrace wrote a
        # large tracking event every eye frame and sampled the whole app at 10 Hz
        # even while the panel was hidden. Normal users should pay zero tracing
        # cost until they explicitly open/start diagnostics.
        set_active_session(None)

    def tr(self, key: str) -> str:
        table = COPY.get(self.language, COPY["en"])
        return table.get(key, COPY["en"].get(key, key))

    def set_language(self, language: str) -> None:
        self.language = language if language in COPY else "en"
        self.setWindowTitle(self.tr("window"))
        if self.session.active:
            self.state_label.setText(self.tr("recording"))
            self.path_label.setText(f"{self.tr('temporary')} · {self.session.session_dir}")
        else:
            self.state_label.setText(self.tr("stopped"))
        self.note_input.setPlaceholderText(self.tr("placeholder"))
        self.include_images_once.setText(SNAPSHOT_LABEL[self.language])
        self.start_button.setText(self.tr("start"))
        self.mark_button.setText(self.tr("mark"))
        self.export_button.setText(self.tr("export"))
        self.always_on_top.setText(self.tr("top"))
        if self.latest_snapshot:
            self.live_text.setPlainText(self._format_snapshot(self.latest_snapshot))

    def _notify_visibility(self):
        callback = getattr(self.parent_app, "refresh_auxiliary_window_buttons", None)
        if callable(callback):
            callback()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self.session.active:
            self.start_session()
        else:
            set_active_session(self.session)
        self._notify_visibility()

    def hideEvent(self, event) -> None:
        self.include_images_once.setChecked(False)
        # Pause high-rate hooks while hidden. The writer can remain idle so a
        # user reopening the panel continues the same trace without normal-mode
        # CPU/disk cost.
        set_active_session(None)
        super().hideEvent(event)
        self._notify_visibility()

    def _toggle_topmost(self, enabled: bool) -> None:
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(enabled))
        if visible:
            self.show()

    def start_session(self) -> None:
        self.include_images_once.setChecked(False)
        if self.session.active:
            # The explicit NEW TRACE button intentionally starts a clean trace.
            self.session.stop_and_export()
        path = self.session.start()
        set_active_session(self.session)
        self.state_label.setText(self.tr("recording"))
        self.path_label.setText(f"{self.tr('temporary')}: {path}")

    def _ensure_session(self) -> None:
        if not self.session.active:
            path = self.session.start()
            set_active_session(self.session)
            self.state_label.setText(self.tr("recording"))
            self.path_label.setText(f"{self.tr('temporary')}: {path}")

    def export_failure(self, kind: str, message: str) -> Path | None:
        """Freeze the complete trace on a calibration failure, then re-arm."""
        self._ensure_session()
        snapshot = self.latest_snapshot or self.snapshot_provider()
        text = f"{kind}: {message}"
        self.session.record_event("automatic_failure_export", {"kind": kind, "message": message})
        self.include_images_once.setChecked(False)
        self.session.mark_problem(text, snapshot, {})
        path = self.session.stop_and_export()
        if path is not None:
            self.state_label.setText(self.tr("exported"))
            self.path_label.setText(str(path))
        set_active_session(None)
        return path

    def mark_problem(self, note: str | None = None) -> int:
        if not self.session.active:
            self._ensure_session()
        text = str(note or self.note_input.text().strip() or self.tr("problem"))
        snapshot = self.latest_snapshot or self.snapshot_provider()
        requested = self.include_images_once.isChecked()
        self.include_images_once.setChecked(False)
        marker_id = self.session.mark_problem(text, snapshot, self.image_provider() if requested else {})
        self.note_input.clear()
        self.state_label.setText(self.tr("saved").format(id=marker_id, text=text))
        return marker_id

    def stop_and_export(self) -> Path | None:
        self.include_images_once.setChecked(False)
        path = self.session.stop_and_export()
        set_active_session(None)
        if path is not None:
            self.state_label.setText(self.tr("exported"))
            self.path_label.setText(str(path))
        return path

    def refresh_snapshot(self) -> None:
        if not self.isVisible():
            return
        try:
            snapshot = self.snapshot_provider()
        except Exception as exc:
            self.live_text.setPlainText(self.tr("read_error").format(error=exc))
            return
        self.latest_snapshot = snapshot
        if self.session.active:
            self.session.record_snapshot(snapshot)
        self.live_text.setPlainText(self._format_snapshot(snapshot))

    def _value(self, value):
        if isinstance(value, bool):
            return LOCALIZED[self.language]["diag_yes" if value else "diag_no"]
        return "—" if value is None else value

    def _format_eye(self, name: str, eye: dict[str, Any]) -> list[str]:
        return [
            name,
            f"  {LOCALIZED[self.language]['diag_camera']} {eye.get('fps', 0):>3} FPS · {LOCALIZED[self.language]['tracking_tab']} {eye.get('tracking_hz', 0):5.1f} Hz · Classic {eye.get('processing_ms', 0):5.1f} ms",
            f"  {self.tr('pupil')} {self._value(eye.get('pupil_detected'))} · x {eye.get('pupil_x')} · y {eye.get('pupil_y')} · {self.tr('confidence')} {eye.get('confidence', 0):.3f}",
            f"  {LOCALIZED[self.language]['diag_threshold']} {self._value(eye.get('auto_threshold'))} → {LOCALIZED[self.language]['diag_target']} {eye.get('auto_threshold_target', 0):.1f} · {self.tr('confidence')} {eye.get('auto_threshold_confidence', 0):.3f} · {LOCALIZED[self.language]['diag_seed']} {eye.get('pupil_seed_roi')}",
            f"  ROI {eye.get('roi')} · {self.tr('detector')} {eye.get('detector_mode')} · {LOCALIZED[self.language]['diag_mask']} {eye.get('mask_source')} · {self.tr('candidates')} {eye.get('candidate_count')} · {self.tr('score')} {eye.get('best_candidate_score', 0):.3f}",
            f"  {self.tr('lost')} {eye.get('lost_frames')} · {LOCALIZED[self.language]['diag_reject']} {eye.get('rejection_reason') or self.tr('no_error')}",
            f"  {self.tr('gaze')} {eye.get('look_x', 0):+.3f}, {eye.get('look_y', 0):+.3f} · {LOCALIZED[self.language]['diag_cal']} {eye.get('calibration_quality', 0):.1f}% · {LOCALIZED[self.language]['diag_lag']} {eye.get('calibration_lag_ms', 0):.1f} ms",
            f"  {self.tr('closure')} {eye.get('closure', 0):.3f} · Classic {phase_label(self.language,eye.get('classic_blink_phase', 'OPEN'))}",
        ]

    def _format_snapshot(self, snapshot: dict[str, Any]) -> str:
        eyes = snapshot.get("eyes", {}) or {}; mouth = snapshot.get("mouth", {}) or {}
        osc = snapshot.get("osc", {}) or {}; cal = snapshot.get("calibration", {}) or {}
        lines = [
            f"PANDORA DIAGNOSTIC · {snapshot.get('version', '')}",
            f"{self.tr('time')} {time.strftime('%H:%M:%S')} · {self.tr('tab')} {snapshot.get('tab', '')}",
            f"{self.tr('calibration')}: {self.tr('active')}={self._value(cal.get('active'))} · {self.tr('phase')}={cal.get('phase')} · {self.tr('samples')}={cal.get('left_samples')}/{cal.get('right_samples')}",
            "",
        ]
        lines += self._format_eye(self.tr("left_eye"), eyes.get("left", {}) or {})
        lines.append("")
        lines += self._format_eye(self.tr("right_eye"), eyes.get("right", {}) or {})
        lines += [
            "", self.tr("face"),
            f"  FPS {mouth.get('fps', 0):.0f} · {self.tr('active')} {self._value(mouth.get('active'))} · {self.tr('confidence')} {mouth.get('confidence', 0):.3f} · {self.tr('reliability')} {mouth.get('reliability', 0):.3f}",
            f"  ROI {mouth.get('roi')} · {self.tr('provider')} {mouth.get('provider_mode')}",
            f"  {self.tr('expressions')}: {mouth.get('dominant_expressions')}",
            "", self.tr("osc"),
            f"  {osc.get('hz', 0)} Hz · {self.tr('send')} {osc.get('send_ms', 0):.2f} ms · {self.tr('packets')} {osc.get('packet_count', 0)}",
            f"  {self.tr('avatar')}: {osc.get('avatar_name') or self.tr('not_detected')} · {self.tr('eyes')} {self._value(osc.get('eye_compatible'))} · {self.tr('mouth')} {self._value(osc.get('mouth_compatible'))}",
            "", self.tr("instruction"),
        ]
        return "\n".join(lines)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_F8:
            self.mark_problem(); event.accept(); return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self.hide()
        event.ignore()
