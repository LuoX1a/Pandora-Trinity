"""Pandora Expression Studio: developer output + lightweight mocap capture."""
from __future__ import annotations
from pandora.ui.release_text import LOCALIZED

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pandora.expressions.protocol import CHANNEL_SPECS, PEP_VERSION


_COPY = {
    'de': {'title': 'Pandora Expression Studio',
     'subtitle': 'Live-Ansicht der Mimik, PEP/OSC-Ausgabe und Aufzeichnung für Gesichtstracking und '
                 'Motion Capture.',
     'filter': 'Gruppe',
     'all': 'Alle',
     'active_only': 'Nur aktive Formen',
     'shape': 'Form',
     'value': 'FINAL',
     'raw': 'ROH',
     'filtered': 'GEFILTERT',
     'confidence': 'KONF.',
     'source': 'Quelle',
     'osc': 'OSC-Pfad',
     'publisher': 'PANDORA EXPRESSION PROTOCOL · OSC',
     'publisher_help': 'PEP v1 überträgt die Gesichtsdaten von Pandora unabhängig von VRChat an '
                       'externe Programme.',
     'enabled': 'PEP-Ausgabe aktivieren',
     'host': 'Host',
     'port': 'Port',
     'hz': 'Hz',
     'apply': 'AUSGABE ANWENDEN',
     'capture': 'AUFNAHME / MOCAP',
     'capture_help': 'CSV speichert die Endwerte pro Bild. JSONL enthält zusätzlich Rohwerte, '
                     'gefilterte Werte, Konfidenz und Metadaten.',
     'csv': '● CSV AUFNEHMEN',
     'jsonl': '● JSONL AUFNEHMEN',
     'stop': '■ STOPP',
     'manifest': 'PEP-MANIFEST EXPORTIEREN',
     'folder': 'ORDNER ÖFFNEN',
     'idle': 'Bereit',
     'recording': 'Aufnahme {fmt} · {frames} Bilder',
     'publishing': 'PEP → {host}:{port} · {hz} Hz',
     'unavailable': 'python-osc nicht verfügbar',
     'saved': 'Datei gespeichert'},
    "es": {
        "title": "Pandora Expression Studio",
        "subtitle": "Referencia en tiempo real, salida PEP/OSC y captura de expresiones para FT y mocap.",
        "filter": "Grupo",
        "all": "Todos",
        "active_only": "Solo shapes activos",
        "shape": "Shape",
        "value": "FINAL",
        "raw": "RAW",
        "filtered": "FILTRADO",
        "confidence": "CONF",
        "source": "Fuente",
        "osc": "Ruta OSC",
        "publisher": "PANDORA EXPRESSION PROTOCOL · OSC",
        "publisher_help": "Salida independiente de VRChat. PEP v1 publica el estado facial canónico de Pandora para herramientas externas.",
        "enabled": "Habilitar salida PEP",
        "host": "Host",
        "port": "Puerto",
        "hz": "Hz",
        "apply": "APLICAR SALIDA",
        "capture": "CAPTURA / MOCAP",
        "capture_help": "CSV guarda los valores finales por frame. JSONL conserva FINAL + RAW + filtrado + confianza + metadata.",
        "csv": "● GRABAR CSV",
        "jsonl": "● GRABAR JSONL",
        "stop": "■ DETENER",
        "manifest": "EXPORTAR MANIFEST PEP",
        "folder": "ABRIR CARPETA",
        "idle": "Listo",
        "recording": "Grabando {fmt} · {frames} frames",
        "publishing": "PEP → {host}:{port} · {hz} Hz",
        "unavailable": "python-osc no disponible",
        "saved": "Archivo guardado",
    },
    "en": {
        "title": "Pandora Expression Studio",
        "subtitle": "Live expression reference, PEP/OSC output and capture for FT development and mocap.",
        "filter": "Group",
        "all": "All",
        "active_only": "Active shapes only",
        "shape": "Shape",
        "value": "FINAL",
        "raw": "RAW",
        "filtered": "FILTERED",
        "confidence": "CONF",
        "source": "Source",
        "osc": "OSC path",
        "publisher": "PANDORA EXPRESSION PROTOCOL · OSC",
        "publisher_help": "Independent from VRChat. PEP v1 publishes Pandora's canonical facial state for external tools.",
        "enabled": "Enable PEP output",
        "host": "Host",
        "port": "Port",
        "hz": "Hz",
        "apply": "APPLY OUTPUT",
        "capture": "CAPTURE / MOCAP",
        "capture_help": "CSV stores final values per frame. JSONL preserves FINAL + RAW + filtered + confidence + metadata.",
        "csv": "● RECORD CSV",
        "jsonl": "● RECORD JSONL",
        "stop": "■ STOP",
        "manifest": "EXPORT PEP MANIFEST",
        "folder": "OPEN FOLDER",
        "idle": "Ready",
        "recording": "Recording {fmt} · {frames} frames",
        "publishing": "PEP → {host}:{port} · {hz} Hz",
        "unavailable": "python-osc unavailable",
        "saved": "File saved",
    },
    "zh": {
        "title": "Pandora Expression Studio",
        "subtitle": "面向 FT 开发与动作捕捉的实时表情参考、PEP/OSC 输出和录制。",
        "filter": "分组", "all": "全部", "active_only": "仅活动表情",
        "shape": "Shape", "value": "FINAL", "raw": "RAW", "filtered": "滤波", "confidence": "置信", "source": "来源", "osc": "OSC 路径",
        "publisher": "PANDORA EXPRESSION PROTOCOL · OSC", "publisher_help": "独立于 VRChat。PEP v1 将 Pandora 的规范化面部状态发送给外部工具。",
        "enabled": "启用 PEP 输出", "host": "主机", "port": "端口", "hz": "Hz", "apply": "应用输出",
        "capture": "录制 / MOCAP", "capture_help": "CSV 保存每帧最终值；JSONL 还保存 RAW、滤波、置信度和元数据。",
        "csv": "● 录制 CSV", "jsonl": "● 录制 JSONL", "stop": "■ 停止", "manifest": "导出 PEP MANIFEST", "folder": "打开文件夹",
        "idle": "就绪", "recording": "正在录制 {fmt} · {frames} 帧", "publishing": "PEP → {host}:{port} · {hz} Hz", "unavailable": "python-osc 不可用", "saved": "文件已保存",
    },
    "ja": {
        "title": "Pandora Expression Studio",
        "subtitle": "FT 開発・モーションキャプチャ向けの表情モニター、PEP/OSC 出力、記録。",
        "filter": "グループ", "all": "すべて", "active_only": "アクティブのみ",
        "shape": "Shape", "value": "FINAL", "raw": "RAW", "filtered": "FILTERED", "confidence": "CONF", "source": "ソース", "osc": "OSC パス",
        "publisher": "PANDORA EXPRESSION PROTOCOL · OSC", "publisher_help": "VRChat とは独立した出力です。PEP v1 は Pandora の正規化フェイス状態を外部ツールへ送ります。",
        "enabled": "PEP 出力を有効化", "host": "ホスト", "port": "ポート", "hz": "Hz", "apply": "出力を適用",
        "capture": "CAPTURE / MOCAP", "capture_help": "CSV は最終値、JSONL は FINAL + RAW + FILTERED + CONF + metadata を保存します。",
        "csv": "● CSV 記録", "jsonl": "● JSONL 記録", "stop": "■ 停止", "manifest": "PEP MANIFEST を出力", "folder": "フォルダーを開く",
        "idle": "準備完了", "recording": "{fmt} 記録中 · {frames} frames", "publishing": "PEP → {host}:{port} · {hz} Hz", "unavailable": "python-osc がありません", "saved": "保存しました",
    },
}


# The destination may be a remote device. State the scope next to the switch.
for _language, _notice in {
    "es": "Al aplicar, PEP envía datos de ojos y boca al destino indicado, incluso si está en otro equipo. Solo durante esta sesión. Desmarca y aplica para detenerlo.",
    "en": "Apply to send eye and mouth data to the specified receiver, which can be another computer. This session only. Clear the box and apply to stop.",
    "de": "Nach dem Anwenden empfängt das angegebene Ziel Augen- und Munddaten, auch auf einem anderen Gerät. Nur für diese Sitzung. Zum Stoppen abwählen und anwenden.",
    "ja": "適用すると、このセッション中は指定した宛先に目と口のデータを送信します。宛先は別の端末の場合があります。停止するにはチェックを外して適用します。",
    "zh": "点击应用后，本次会话会向指定目标发送眼部和嘴部数据。目标可以是其他设备。取消勾选后点击应用即可停止。",
}.items():
    _COPY[_language]["publisher_help"] = _notice


class ExpressionStudioWindow(QWidget):
    def __init__(self, bridge, language: str = "en", parent=None) -> None:
        super().__init__(parent, Qt.Window)
        self.bridge = bridge
        self.language = language if language in _COPY else "en"
        self.copy = _COPY[self.language]
        self.setWindowTitle(f"Pandora Expression Studio · PEP v{PEP_VERSION}")
        self.resize(1180, 720)
        self.setMinimumSize(900, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        self.title_label = QLabel(self.copy["title"])
        self.title_label.setObjectName("pageTitle")
        self.subtitle_label = QLabel(self.copy["subtitle"])
        self.subtitle_label.setObjectName("pageSubtitle")
        self.subtitle_label.setWordWrap(True)
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        header.addLayout(title_box, 1)

        self.category_combo = QComboBox()
        self.category_combo.addItem(self.copy["all"], "all")
        categories = []
        for spec in CHANNEL_SPECS:
            if spec.category not in categories:
                categories.append(spec.category)
        for category in categories:
            self.category_combo.addItem(LOCALIZED[self.language].get("sim_" + category, category), category)
        self.category_combo.currentIndexChanged.connect(self.refresh_table)
        self.active_only = QCheckBox(self.copy["active_only"])
        self.active_only.toggled.connect(self.refresh_table)
        filter_box = QVBoxLayout()
        self.filter_label = QLabel(self.copy["filter"])
        filter_box.addWidget(self.filter_label)
        filter_row = QHBoxLayout()
        filter_row.addWidget(self.category_combo)
        filter_row.addWidget(self.active_only)
        filter_box.addLayout(filter_row)
        header.addLayout(filter_box)
        root.addLayout(header)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            self.copy["shape"], self.copy["value"], self.copy["raw"],
            self.copy["filtered"], self.copy["confidence"], self.copy["source"], self.copy["osc"],
        ])
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for column in (1, 2, 3, 4):
            header_view.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header_view.setSectionResizeMode(5, QHeaderView.Stretch)
        header_view.setSectionResizeMode(6, QHeaderView.Stretch)
        root.addWidget(self.table, 1)

        controls = QHBoxLayout()

        publisher_panel = QFrame()
        publisher_panel.setObjectName("panel")
        publisher_layout = QGridLayout(publisher_panel)
        publisher_layout.setContentsMargins(12, 10, 12, 10)
        self.publisher_title = QLabel(self.copy["publisher"])
        self.publisher_title.setObjectName("sectionTitle")
        self.publisher_help = QLabel(self.copy["publisher_help"])
        self.publisher_help.setObjectName("pageSubtitle")
        self.publisher_help.setWordWrap(True)
        self.publisher_enabled = QCheckBox(self.copy["enabled"])
        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.hz_spin = QSpinBox()
        self.hz_spin.setRange(1, 120)
        self.apply_publisher_button = QPushButton(self.copy["apply"])
        self.apply_publisher_button.clicked.connect(self.apply_publisher)
        publisher_layout.addWidget(self.publisher_title, 0, 0, 1, 6)
        publisher_layout.addWidget(self.publisher_help, 1, 0, 1, 6)
        publisher_layout.addWidget(self.publisher_enabled, 2, 0, 1, 6)
        self.host_label = QLabel(self.copy["host"])
        self.port_label = QLabel(self.copy["port"])
        self.hz_label = QLabel(self.copy["hz"])
        publisher_layout.addWidget(self.host_label, 3, 0)
        publisher_layout.addWidget(self.host_edit, 3, 1)
        publisher_layout.addWidget(self.port_label, 3, 2)
        publisher_layout.addWidget(self.port_spin, 3, 3)
        publisher_layout.addWidget(self.hz_label, 3, 4)
        publisher_layout.addWidget(self.hz_spin, 3, 5)
        publisher_layout.addWidget(self.apply_publisher_button, 4, 0, 1, 6)
        controls.addWidget(publisher_panel, 1)

        capture_panel = QFrame()
        capture_panel.setObjectName("panel")
        capture_layout = QVBoxLayout(capture_panel)
        capture_layout.setContentsMargins(12, 10, 12, 10)
        self.capture_title = QLabel(self.copy["capture"])
        self.capture_title.setObjectName("sectionTitle")
        self.capture_help = QLabel(self.copy["capture_help"])
        self.capture_help.setObjectName("pageSubtitle")
        self.capture_help.setWordWrap(True)
        capture_layout.addWidget(self.capture_title)
        capture_layout.addWidget(self.capture_help)
        record_row = QHBoxLayout()
        self.csv_button = QPushButton(self.copy["csv"])
        self.json_button = QPushButton(self.copy["jsonl"])
        self.stop_button = QPushButton(self.copy["stop"])
        self.stop_button.setEnabled(False)
        self.csv_button.clicked.connect(lambda: self.start_recording("csv"))
        self.json_button.clicked.connect(lambda: self.start_recording("jsonl"))
        self.stop_button.clicked.connect(self.stop_recording)
        record_row.addWidget(self.csv_button)
        record_row.addWidget(self.json_button)
        record_row.addWidget(self.stop_button)
        capture_layout.addLayout(record_row)
        utilities = QHBoxLayout()
        self.manifest_button = QPushButton(self.copy["manifest"])
        self.folder_button = QPushButton(self.copy["folder"])
        self.manifest_button.clicked.connect(self.export_manifest)
        self.folder_button.clicked.connect(self.open_folder)
        utilities.addWidget(self.manifest_button)
        utilities.addWidget(self.folder_button)
        capture_layout.addLayout(utilities)
        controls.addWidget(capture_panel, 1)
        root.addLayout(controls)

        self.status_label = QLabel(self.copy["idle"])
        self.status_label.setObjectName("statusBar")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh)
        self._load_bridge_state()
        self.refresh()

    def set_language(self, language: str) -> None:
        self.language = language if language in _COPY else "en"
        self.copy = _COPY[self.language]
        self.title_label.setText(self.copy["title"])
        self.subtitle_label.setText(self.copy["subtitle"])
        self.active_only.setText(self.copy["active_only"])
        self.filter_label.setText(self.copy["filter"])
        self.category_combo.setItemText(0, self.copy["all"])
        for i in range(1, self.category_combo.count()):
            category = self.category_combo.itemData(i)
            self.category_combo.setItemText(i, LOCALIZED[self.language].get("sim_" + category, category))
        self.table.setHorizontalHeaderLabels([
            self.copy["shape"], self.copy["value"], self.copy["raw"],
            self.copy["filtered"], self.copy["confidence"], self.copy["source"], self.copy["osc"],
        ])
        self.publisher_title.setText(self.copy["publisher"])
        self.publisher_help.setText(self.copy["publisher_help"])
        self.publisher_enabled.setText(self.copy["enabled"])
        self.host_label.setText(self.copy["host"])
        self.port_label.setText(self.copy["port"])
        self.hz_label.setText(self.copy["hz"])
        self.apply_publisher_button.setText(self.copy["apply"])
        self.capture_title.setText(self.copy["capture"])
        self.capture_help.setText(self.copy["capture_help"])
        self.csv_button.setText(self.copy["csv"])
        self.json_button.setText(self.copy["jsonl"])
        self.stop_button.setText(self.copy["stop"])
        self.manifest_button.setText(self.copy["manifest"])
        self.folder_button.setText(self.copy["folder"])
        self.refresh()

    def _load_bridge_state(self) -> None:
        status = self.bridge.status()
        self.publisher_enabled.setChecked(bool(status.get("publisher_enabled", False)))
        self.host_edit.setText(str(status.get("publisher_host", "127.0.0.1")))
        self.port_spin.setValue(int(status.get("publisher_port", 9015)))
        self.hz_spin.setValue(int(status.get("publisher_hz", 60)))

    def showEvent(self, event) -> None:  # pragma: no cover - Qt visual code
        if not self.refresh_timer.isActive():
            self.refresh_timer.start()
        self._load_bridge_state()
        self.refresh()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # pragma: no cover - Qt visual code
        self.refresh_timer.stop()
        super().hideEvent(event)

    @staticmethod
    def _cell(text: str, align=Qt.AlignLeft | Qt.AlignVCenter) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(align)
        return item

    def refresh_table(self) -> None:
        snapshot = dict(self.bridge.latest_snapshot or {})
        channels = dict(snapshot.get("channels", {}) or {})
        category = self.category_combo.currentData() or "all"
        active_only = self.active_only.isChecked()
        rows = []
        for spec in CHANNEL_SPECS:
            if category != "all" and spec.category != category:
                continue
            entry = dict(channels.get(spec.name, {}) or {})
            value = float(entry.get("value", spec.neutral))
            if active_only and abs(value - spec.neutral) < 0.01:
                continue
            rows.append((spec, entry))

        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(rows))
            for row, (spec, entry) in enumerate(rows):
                available = bool(entry.get("available", False))
                value = float(entry.get("value", spec.neutral))
                raw = float(entry.get("raw", value))
                filtered = float(entry.get("filtered", value))
                confidence = float(entry.get("confidence", 0.0))
                source = str(entry.get("source", "Unavailable"))
                self.table.setItem(row, 0, self._cell(spec.name))
                self.table.setItem(row, 1, self._cell(f"{value:+.3f}" if spec.minimum < 0 else f"{value:.3f}", Qt.AlignCenter))
                self.table.setItem(row, 2, self._cell(f"{raw:+.3f}" if spec.minimum < 0 else f"{raw:.3f}", Qt.AlignCenter))
                self.table.setItem(row, 3, self._cell(f"{filtered:+.3f}" if spec.minimum < 0 else f"{filtered:.3f}", Qt.AlignCenter))
                self.table.setItem(row, 4, self._cell(f"{confidence:.0%}" if available else "—", Qt.AlignCenter))
                self.table.setItem(row, 5, self._cell(source if available else "—"))
                self.table.setItem(row, 6, self._cell(spec.osc_address))
        finally:
            self.table.setUpdatesEnabled(True)

    def refresh(self) -> None:
        self.refresh_table()
        status = self.bridge.status()
        messages = []
        if status.get("publisher_error"):
            messages.append(f"PEP ERROR · {status['publisher_error']}")
        elif status.get("publisher_enabled"):
            messages.append(self.copy["publishing"].format(
                host=status.get("publisher_host"), port=status.get("publisher_port"), hz=status.get("publisher_hz")
            ))
        elif not status.get("pythonosc_available"):
            messages.append(self.copy["unavailable"])
        if status.get("recording"):
            messages.append(self.copy["recording"].format(
                fmt=str(status.get("recording_format", "")).upper(), frames=int(status.get("recording_frames", 0))
            ))
        if status.get("recording_error"):
            messages.append(f"CAPTURE ERROR · {status['recording_error']}")
        if not messages:
            messages.append(self.copy["idle"])
        self.status_label.setText("   ·   ".join(messages))
        recording = bool(status.get("recording"))
        self.csv_button.setEnabled(not recording)
        self.json_button.setEnabled(not recording)
        self.stop_button.setEnabled(recording)

    def apply_publisher(self) -> None:
        self.bridge.configure_publisher(
            self.publisher_enabled.isChecked(),
            self.host_edit.text(),
            self.port_spin.value(),
            self.hz_spin.value(),
        )
        self._load_bridge_state()
        self.refresh()

    def start_recording(self, fmt: str) -> None:
        suggested = self.bridge.default_capture_path(fmt)
        if fmt == "csv":
            path, _ = QFileDialog.getSaveFileName(self, self.copy["capture"], str(suggested), "CSV (*.csv)")
        else:
            path, _ = QFileDialog.getSaveFileName(self, self.copy["capture"], str(suggested), "JSON Lines (*.jsonl)")
        if not path:
            return
        try:
            self.bridge.start_recording(path, fmt)
        except Exception as error:
            QMessageBox.critical(self, "Pandora Expression Studio", str(error))
        self.refresh()

    def stop_recording(self) -> None:
        self.bridge.stop_recording()
        self.refresh()

    def export_manifest(self) -> None:
        default = self.bridge.capture_directory / f"Pandora_Expressions_PEP_v{PEP_VERSION.replace('.', '_')}.json"
        path, _ = QFileDialog.getSaveFileName(self, self.copy["manifest"], str(default), "JSON (*.json)")
        if not path:
            return
        try:
            saved = self.bridge.export_manifest(path)
            self.status_label.setText(f"{self.copy['saved']}: {saved}")
        except Exception as error:
            QMessageBox.critical(self, "Pandora Expression Studio", str(error))

    def open_folder(self) -> None:
        self.bridge.capture_directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.bridge.capture_directory).resolve())))
