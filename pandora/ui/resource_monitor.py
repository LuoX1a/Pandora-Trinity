from __future__ import annotations
from pandora.ui.release_text import label as ui_label

from collections import deque
import os
import time
from typing import Callable, Mapping

try:
    import psutil
except Exception:  # pragma: no cover - optional fallback
    psutil = None

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel, QWidget, QSizePolicy


class MetricDial(QWidget):
    """Theme-aware compact dial used by Pandora's performance card."""

    def __init__(self, title: str, suffix: str = "%", parent=None) -> None:
        super().__init__(parent)
        self.title = title
        self.suffix = suffix
        self.value = 0.0
        self.maximum = 100.0
        self._accent = QColor("#9d4edd")
        self._track = QColor("#302b3e")
        self._text = QColor("#f6f3fb")
        self._muted = QColor("#9d96ad")
        self.setMinimumSize(126, 146)
        self.setMaximumSize(170, 176)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

    def set_palette(self, accent: str, track: str, text: str, muted: str) -> None:
        self._accent = QColor(accent)
        self._track = QColor(track)
        self._text = QColor(text)
        self._muted = QColor(muted)
        self.update()

    def set_value(self, value: float, maximum: float = 100.0, suffix: str | None = None) -> None:
        self.value = max(0.0, float(value))
        self.maximum = max(0.001, float(maximum))
        if suffix is not None:
            self.suffix = suffix
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        label_space = 28
        dial_height = max(70, self.height() - label_space)
        side = min(self.width(), dial_height) - 18
        rect = QRectF((self.width() - side) / 2, 7, side, side)
        start_angle = 225 * 16
        span_total = -270 * 16
        ratio = min(1.0, self.value / self.maximum)

        painter.setPen(QPen(self._track, 9, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect.adjusted(8, 8, -8, -8), start_angle, span_total)
        painter.setPen(QPen(self._accent, 9, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect.adjusted(8, 8, -8, -8), start_angle, int(span_total * ratio))

        painter.setPen(self._text)
        display = f"{self.value:.0f}{self.suffix}"
        font=QFont("Trebuchet MS", 15, QFont.Bold)
        painter.setFont(font)
        while font.pointSize()>8 and painter.fontMetrics().horizontalAdvance(display)>rect.width()-25:
            font.setPointSize(font.pointSize()-1)
            painter.setFont(font)
        painter.drawText(rect.adjusted(0, 10, 0, -14), Qt.AlignCenter, display)
        painter.setPen(self._muted)
        painter.setFont(QFont("Trebuchet MS", 9, QFont.DemiBold))
        title_rect = QRectF(0, self.height() - 31, self.width(), 31)
        painter.drawText(title_rect, Qt.AlignCenter | Qt.TextWordWrap, self.title)
        painter.end()


class ResourceMonitorWidget(QFrame):
    """Attractive process-only monitor with smoothed, Task-Manager-like CPU."""

    def __init__(self, snapshot_provider: Callable[[], Mapping[str, object]], parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        self.snapshot_provider = snapshot_provider
        self._process = psutil.Process(os.getpid()) if psutil is not None else None
        self._logical_cpus = max(1, int(psutil.cpu_count(logical=True) or 1)) if psutil else 1
        self._cpu_samples: deque[float] = deque(maxlen=4)
        self._ram_samples: deque[float] = deque(maxlen=3)
        self.memory = {}
        self._peak_uss = 0.
        self._cpu_warmed = False
        if self._process is not None:
            try:
                # First psutil CPU reading is intentionally a baseline only.
                self._process.cpu_percent(None)
                self._cpu_warmed = True
            except Exception:
                pass

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 14)
        root.setSpacing(9)
        self.ui_language = "es"
        self.title_label = QLabel("RENDIMIENTO DE PANDORA")
        self.title_label.setObjectName("sectionTitle")
        self.subtitle_label = QLabel(
            "Uso de recursos de Pandora en tiempo real."
        )
        self.subtitle_label.setObjectName("pageSubtitle")
        self.subtitle_label.setWordWrap(True)
        root.addWidget(self.title_label)
        root.addWidget(self.subtitle_label)

        dials = QHBoxLayout()
        dials.setSpacing(26)
        self.cpu_dial = MetricDial("CPU DE PANDORA")
        self.ram_dial = MetricDial("RAM PRIVADA", " MiB")
        self.fps_dial = MetricDial("FRECUENCIA DE TRACKING", " Hz")
        dials.addStretch(1)
        dials.addWidget(self.cpu_dial)
        dials.addWidget(self.ram_dial)
        dials.addWidget(self.fps_dial)
        dials.addStretch(1)
        root.addLayout(dials)

        self.pipeline_label = QLabel("")
        self.pipeline_label.setObjectName("statusBar")
        self.pipeline_label.setWordWrap(True)
        self.pipeline_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(self.pipeline_label)

        self._last_refresh = time.perf_counter()
        self._frame_count = 0
        self._ui_fps = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

    def set_language(self, language: str) -> None:
        self.ui_language = language if language in {"es", "en", "zh", "ja", "de"} else "en"
        copy = {
            "es": (
                "RENDIMIENTO DE PANDORA",
                "Uso de recursos de Pandora en tiempo real.",
                "CPU DE PANDORA", "RAM PRIVADA", "FRECUENCIA DE TRACKING",
            ),
            "en": (
                "PANDORA PERFORMANCE",
                "Pandora resource usage in real time.",
                "PANDORA CPU", "PRIVATE RAM", "TRACKING FREQUENCY",
            ),
            "zh": (
                "PANDORA 性能",
                "实时显示 Pandora 的资源占用。",
                "PANDORA CPU", "专用内存", "跟踪频率",
            ),
            "ja": (
                "PANDORA パフォーマンス",
                "Pandora のリソース使用量をリアルタイムで表示します。",
                "PANDORA CPU", "プライベート RAM", "トラッキング周波数",
            ),
            "de": (
                "PANDORA-LEISTUNG",
                "Ressourcennutzung von Pandora in Echtzeit.",
                "PANDORA CPU", "PRIVATER RAM", "TRACKING-FREQUENZ",
            ),
        }[self.ui_language]
        self.title_label.setText(copy[0])
        self.subtitle_label.setText(copy[1])
        self.cpu_dial.title, self.ram_dial.title, self.fps_dial.title = copy[2:]
        self.cpu_dial.update(); self.ram_dial.update(); self.fps_dial.update()

    def set_palette(self, accent: str, border: str, text: str, muted: str) -> None:
        for dial in (self.cpu_dial, self.ram_dial, self.fps_dial):
            dial.set_palette(accent, border, text, muted)

    def mark_ui_frame(self) -> None:
        self._frame_count += 1

    @staticmethod
    def _timing(value: object, waiting: str) -> str:
        try:
            number = float(value or 0.0)
        except Exception:
            number = 0.0
        return waiting if number <= 0.0001 else f"{number:.2f} ms"

    def _read_process_memory_mb(self) -> float:
        if self._process is None:
            return 0.0
        try:
            # USS/private memory is the amount uniquely owned by Pandora and is
            # less confusing than virtual size or shared resident pages.
            full = self._process.memory_full_info()
            self.memory.update(rss_mib=round(full.rss/2**20,1),
                               private_mib=round(getattr(full,"private",0)/2**20,1))
            value = getattr(full, "uss", None)
            if value is None:
                value = self._process.memory_info().rss
            return float(value) / (1024.0 * 1024.0)
        except Exception:
            try:
                return self._process.memory_info().rss / (1024.0 * 1024.0)
            except Exception:
                return 0.0

    def refresh(self) -> None:
        now = time.perf_counter()
        elapsed = max(0.001, now - self._last_refresh)
        self._ui_fps = self._frame_count / elapsed
        self._frame_count = 0
        self._last_refresh = now

        cpu = 0.0
        ram_mb = 0.0
        threads = 0
        if self._process is not None:
            try:
                raw_cpu = float(self._process.cpu_percent(None))
                # psutil permits one process to reach N*100% on N logical CPUs.
                # Task Manager presents that same load as a fraction of the full
                # machine, so normalize by logical CPU count before display.
                normalized = max(0.0, min(100.0, raw_cpu / self._logical_cpus))
                self._cpu_samples.append(normalized)
                cpu = sum(self._cpu_samples) / len(self._cpu_samples)
                ram_now = self._read_process_memory_mb()
                self._ram_samples.append(ram_now)
                ram_mb = sum(self._ram_samples) / len(self._ram_samples)
                threads = self._process.num_threads()
            except Exception:
                pass

        snapshot = dict(self.snapshot_provider() or {})
        self._peak_uss = max(self._peak_uss, ram_mb)
        self.memory.update(uss_avg_mib=round(ram_mb,1),peak_uss_avg_mib=round(self._peak_uss,1),
                           vr=bool(snapshot.get("vr_active")),tab=snapshot.get("tab_index"))
        self.ram_dial.setToolTip(
            f"USS {ram_mb:.0f} MiB  ·  ↑ {self._peak_uss:.0f} MiB\n"
            f"RSS {self.memory.get('rss_mib',0):.0f} MiB  ·  {ui_label(self.ui_language,'mem_private')} {self.memory.get('private_mib',0):.0f} MiB")
        self.cpu_dial.set_value(cpu, 100.0, "%")
        # A fixed human scale keeps the gauge stable while the number remains
        # exact in the centre. It expands only when Pandora genuinely exceeds it.
        ram_scale = max(1024.0, ((ram_mb // 512.0) + 1.0) * 512.0)
        self.ram_dial.set_value(ram_mb, ram_scale, " MiB")
        tracking_hz = max(0.0, float(snapshot.get("tracking_hz", 0.0) or 0.0))
        self.fps_dial.set_value(tracking_hz, 30.0, " Hz")

        labels = {
            "es": {"pipe":"PIPELINE", "ui":"Interfaz", "threads":"Hilos", "waiting":"En espera"},
            "en": {"pipe":"PIPELINE", "ui":"UI update", "threads":"Threads", "waiting":"Standby"},
            "zh": {"pipe":"处理流程", "ui":"界面更新", "threads":"线程", "waiting":"待机"},
            "ja": {"pipe":"パイプライン", "ui":"UI 更新", "threads":"スレッド", "waiting":"待機中"},
            "de": {"pipe":"PIPELINE", "ui":"UI-Aktualisierung", "threads":"Threads", "waiting":"Warten"},
        }[self.ui_language]
        wait = labels["waiting"]
        mouth_name = str(snapshot.get("mouth_engine_name") or "Motor facial")
        eye_name = str(snapshot.get("eye_engine_name") or "Ocular")
        pipeline_text = (
            f"{labels['pipe']}\n"
            f"{mouth_name}  {self._timing(snapshot.get('mouth_ms'), wait)}   ·   "
            f"{eye_name} 1  {self._timing(snapshot.get('left_eye_ms'), wait)}   ·   "
            f"{eye_name} 2  {self._timing(snapshot.get('right_eye_ms'), wait)}\n"
            f"{labels['ui']}  {self._timing(snapshot.get('ui_ms'), wait)}   ·   "
            f"OSC  {self._timing(snapshot.get('osc_ms'), wait)}   ·   "
            f"{labels['threads']}  {threads}"
        )
        self.pipeline_label.setText(pipeline_text)
