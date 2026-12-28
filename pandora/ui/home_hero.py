"""Static Pandora Fox home panel for Trinity R15."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QSizePolicy, QWidget, QStackedLayout

from .theme_engine import get_theme, normalize_theme_name


class PandoraHomeHero(QFrame):
    """Theme-aware illustrated status card used on Pandora's Home tab."""

    def __init__(self, asset_root: str | Path, parent=None) -> None:
        super().__init__(parent)
        self.asset_root = Path(asset_root)
        self.theme_name = "Pandora"
        self.ui_language = "es"
        self._accent_override = None
        self._tracking_ready = False
        self._left_ready = False
        self._right_ready = False
        self._gaze_x = 0.0
        self._gaze_y = 0.0
        self._left_closure = 0.0
        self._right_closure = 0.0
        self.setObjectName("homeHero")
        self.setMinimumSize(520, 330)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAttribute(Qt.WA_StyledBackground, False)

        root = QVBoxLayout(self)
        root.setContentsMargins(42, 34, 42, 34)
        root.setSpacing(0)

        self.content = QWidget(self)
        self.content.setAttribute(Qt.WA_TranslucentBackground, True)
        self.content_stack = QStackedLayout(self.content)
        self.content_stack.setContentsMargins(0, 0, 0, 0)

        self.fallback_page = QWidget(self.content)
        self.fallback_page.setAttribute(Qt.WA_TranslucentBackground, True)
        fallback_root = QVBoxLayout(self.fallback_page)
        fallback_root.setContentsMargins(0, 0, 0, 0)
        fallback_root.setSpacing(7)
        fallback_root.addStretch(1)

        self.fox = QLabel()
        self.fox.setObjectName("homeHeroFox")
        self.fox.setAlignment(Qt.AlignCenter)
        self.fox.setAttribute(Qt.WA_TranslucentBackground, True)
        fox_path = self.asset_root / "pandora_fox_mark.png"
        pix = QPixmap(str(fox_path))
        if not pix.isNull():
            self.fox.setPixmap(pix.scaled(126, 126, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        fallback_root.addWidget(self.fox, 0, Qt.AlignCenter)

        self.title = QLabel()
        self.title.setObjectName("homeHeroTitle")
        self.title.setAlignment(Qt.AlignCenter)
        fallback_root.addWidget(self.title)
        fallback_root.addStretch(1)
        self._refresh_copy()

        self.content_stack.addWidget(self.fallback_page)
        self.content_stack.setCurrentWidget(self.fallback_page)
        root.addWidget(self.content, 1)
        self.set_theme("Pandora")
    def prepare_startup_preview(self) -> tuple[bool, str]:
        return not self.fox.pixmap().isNull(), "Pandora Fox"

    def sizeHint(self) -> QSize:
        return QSize(760, 455)

    def set_preview_scale(self, zoom: float) -> None:
        # A fixed illustration does not need a video preview zoom.
        return

    def set_theme(self, theme_name: str) -> None:
        self.theme_name = normalize_theme_name(theme_name)
        self.update()

    def set_accent(self, accent: str) -> None:
        self._accent_override = str(accent or "")
        self.update()

    def set_palette(self, *args, **kwargs) -> None:
        self.update()

    def set_diagnostics_visible(self, visible: bool) -> None:
        # Compatibility no-op for old persisted state. The 1.0.28 Home hero is
        # intentionally not a diagnostic/renderer surface.
        return

    def set_language(self, language: str) -> None:
        self.ui_language = language if language in {"es", "en", "zh", "ja", "de"} else "en"
        self._refresh_copy()

    _CORE_STATES = {
        "es": ("CORE EN ESPERA", "CONECTANDO", "CORE ACTIVO"),
        "en": ("CORE STANDBY", "CONNECTING", "CORE ACTIVE"),
        "zh": ("核心待机", "连接中", "核心已启动"),
        "ja": ("コア待機中", "接続中", "コア稼働中"),
        "de": ("CORE BEREIT", "VERBINDE", "CORE AKTIV"),
    }

    def _refresh_copy(self) -> None:
        index = 2 if self._tracking_ready else int(self._left_ready or self._right_ready)
        title = self._CORE_STATES.get(self.ui_language, self._CORE_STATES["en"])[index]
        if self.title.text() != title:
            self.title.setText(title)

    def set_state(
        self, left_x, left_y, right_x, right_y,
        left_closure, right_closure, left_ready, right_ready,
        left_squint=0.0, right_squint=0.0,
    ) -> None:
        self._left_ready = bool(left_ready)
        self._right_ready = bool(right_ready)
        self._tracking_ready = self._left_ready and self._right_ready
        if self._tracking_ready:
            self._gaze_x = max(-1.0, min(1.0, (float(left_x) + float(right_x)) * 0.5))
            self._gaze_y = max(-1.0, min(1.0, (float(left_y) + float(right_y)) * 0.5))
        else:
            self._gaze_x = 0.0
            self._gaze_y = 0.0
        self._left_closure = max(0.0, min(1.0, float(left_closure)))
        self._right_closure = max(0.0, min(1.0, float(right_closure)))
        self._refresh_copy()
        self.update()

    def set_mouth_state(self, snapshot: dict | None) -> None:
        return

    def paintEvent(self, event) -> None:  # pragma: no cover - visual Qt code
        spec = get_theme(self.theme_name)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        ink = QColor(spec.ink)
        panel = QColor(spec.panel)
        panel_alt = QColor(spec.panel_alt)
        accent = QColor(self._accent_override or spec.accent)
        secondary = QColor(spec.accent_secondary)

        p.setPen(QPen(ink, 5.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(panel)
        p.drawRoundedRect(r, 28, 28)
        inner = r.adjusted(11, 11, -11, -11)
        p.setPen(QPen(accent, 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(inner, 22, 22)

        # Quiet illustrated background language from the reference: solid
        # diagonal ribbons + small sparkles, never a raster/glitch texture.
        p.setOpacity(0.28)
        p.setPen(QPen(panel_alt, 14, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(int(inner.right() - 130), int(inner.top() + 50), int(inner.right() - 30), int(inner.top() + 150))
        p.drawLine(int(inner.left() + 35), int(inner.bottom() - 120), int(inner.left() + 125), int(inner.bottom() - 30))
        p.setOpacity(0.16)
        watermark = QPixmap(str(self.asset_root / "pandora_fox_mark.png"))
        if not watermark.isNull():
            watermark = watermark.scaled(260, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(int(inner.right() - watermark.width() + 28), int(inner.bottom() - watermark.height() + 20), watermark)
        p.setOpacity(1.0)

        # Corner brackets.
        bracket = 48
        p.setPen(QPen(accent, 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(int(inner.left()+12), int(inner.top()+52), int(inner.left()+12), int(inner.top()+12))
        p.drawLine(int(inner.left()+12), int(inner.top()+12), int(inner.left()+bracket), int(inner.top()+12))
        p.setPen(QPen(secondary, 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(int(inner.right()-12), int(inner.bottom()-52), int(inner.right()-12), int(inner.bottom()-12))
        p.drawLine(int(inner.right()-12), int(inner.bottom()-12), int(inner.right()-bracket), int(inner.bottom()-12))

        # Sparkles.
        for x, y, c, size in (
            (0.13, 0.72, secondary, 8), (0.88, 0.17, accent, 10),
            (0.91, 0.25, secondary, 5), (0.58, 0.22, accent, 6),
        ):
            cx = inner.left() + inner.width()*x
            cy = inner.top() + inner.height()*y
            path = QPainterPath()
            path.moveTo(cx, cy-size)
            path.lineTo(cx+size*0.35, cy-size*0.35)
            path.lineTo(cx+size, cy)
            path.lineTo(cx+size*0.35, cy+size*0.35)
            path.lineTo(cx, cy+size)
            path.lineTo(cx-size*0.35, cy+size*0.35)
            path.lineTo(cx-size, cy)
            path.lineTo(cx-size*0.35, cy-size*0.35)
            path.closeSubpath()
            p.fillPath(path, c)

        # Small live eye pair near the top-right. It is purely decorative and
        # reflects the already-computed canonical gaze without becoming another
        # tracker or renderer dependency.
        eye_y = inner.top() + 42
        eye_x = inner.right() - 82
        for index, closure in enumerate((self._left_closure, self._right_closure)):
            cx = eye_x + index * 34
            p.setPen(QPen(ink, 2.5))
            p.setBrush(QColor(spec.panel_alt))
            h = max(3.0, 14.0 * (1.0 - closure))
            p.drawEllipse(QRectF(cx-12, eye_y-h/2, 24, h))
            if h > 6:
                dx = self._gaze_x * 4.0
                dy = self._gaze_y * 2.5
                p.setPen(Qt.NoPen)
                p.setBrush(accent if index == 0 else secondary)
                p.drawEllipse(QRectF(cx-3+dx, eye_y-3+dy, 6, 6))
        p.end()
