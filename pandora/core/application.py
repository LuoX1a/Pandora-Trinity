"""Application bootstrap for Pandora’s Wave 1.5 · Semantic Lab."""
from __future__ import annotations

import os
import sys
import faulthandler
import traceback
import time
import threading
from pathlib import Path

from .device_registry import DeviceRegistry
from .event_bus import EventBus
from .logger import configure_logging, get_logger
from .settings import SettingsManager
from pandora.tracking import TrackingRuntimeManager


def _append_startup_phase(path: Path, message: str) -> None:
    """Best-effort startup trace for diagnosing packaged builds on other PCs."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {message}\n")
    except Exception:
        pass


class PandoraApplication:
    def __init__(self, project_root: Path | None = None) -> None:
        # Resources live beside the native executable in Nuitka standalone mode.
        # User-owned settings and logs must remain persistent and writable.
        self.project_root = project_root or Path(__file__).resolve().parents[2]
        local_app_data = Path(
            os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
        )
        self.user_data_root = local_app_data / "Pandora"
        self.startup_log_path = self.user_data_root / "logs" / "startup.log"
        _append_startup_phase(self.startup_log_path, "Pandora 1.5 Semantic Lab bootstrap begin")
        self.settings = SettingsManager(self.user_data_root / "config" / "settings.json")
        self.events = EventBus()
        self.devices = DeviceRegistry(self.events)
        configure_logging(
            self.user_data_root / "logs",
            self.settings.get("logging.level", "INFO"),
        )
        self.log = get_logger("application")
        self.tracking = TrackingRuntimeManager()
        self._crash_log_handle = None
        try:
            crash_path = self.user_data_root / "logs" / "pandora_crash.log"
            crash_path.parent.mkdir(parents=True, exist_ok=True)
            self._crash_log_handle = crash_path.open("a", encoding="utf-8")
            faulthandler.enable(file=self._crash_log_handle, all_threads=True)
        except Exception as error:
            self.log.warning("Crash log could not be enabled: %s", error)

        def _report_unhandled(exc_type, exc_value, exc_traceback):
            self.log.critical(
                "Unhandled exception\n%s",
                "".join(traceback.format_exception(exc_type, exc_value, exc_traceback)),
            )
            sys.__excepthook__(exc_type, exc_value, exc_traceback)

        sys.excepthook = _report_unhandled

        def _report_thread_unhandled(args):
            self.log.critical(
                "Unhandled worker-thread exception in %s\n%s",
                getattr(getattr(args, "thread", None), "name", "unknown"),
                "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)),
            )

        try:
            threading.excepthook = _report_thread_unhandled
        except Exception:
            pass

    def run(self) -> int:
        # 1.0.28 starts with tracking, OSC, calibration and hardware
        # discovery as the only startup dependencies.
        _append_startup_phase(self.startup_log_path, "Runtime reset complete; starting minimal splash UI")

        # Create the Qt application and show the branded splash BEFORE the slow
        # imports/model/runtime initialization. This makes the splash a real
        # startup screen instead of a one-frame flash immediately before Home.
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QIcon, QPixmap
        from PySide6.QtWidgets import QApplication, QSplashScreen

        self.log.info("Starting Pandora 1.5 Semantic Lab")
        app = QApplication.instance() or QApplication(sys.argv)
        # Pandora may intentionally have no visible top-level window while it
        # continues tracking in the notification area.
        app.setQuitOnLastWindowClosed(False)
        _append_startup_phase(self.startup_log_path, "QApplication created")
        icon_path = self.project_root / "assets" / "pandoras_wave_icon.png"
        if icon_path.is_file():
            app.setWindowIcon(QIcon(str(icon_path)))

        splash = None
        splash_started = time.monotonic()
        try:
            # 1.0.28 restores Pandora's original minimal splash: a neutral
            # light field with the fox mark only.  The splash intentionally
            # does not follow app themes, show fake progress, or duplicate
            # the Pandora wordmark.  It is a small, reliable startup surface
            # whose only job is to make launch feel deliberate.
            splash_path = self.project_root / "assets" / "pandora_splash.png"
            splash_pixmap = QPixmap(str(splash_path))
            if splash_pixmap.isNull():
                raise FileNotFoundError(f"Splash asset missing or unreadable: {splash_path}")

            splash = QSplashScreen(splash_pixmap)
            splash.show()
            screen = app.primaryScreen()
            if screen is not None:
                geometry = screen.availableGeometry()
                splash.move(geometry.center() - splash.rect().center())
            splash.raise_()
            app.processEvents()
            _append_startup_phase(self.startup_log_path, "Minimal splash visible")
        except Exception as error:
            self.log.debug("Splash screen unavailable: %s", error)

        # Import the large legacy UI only after the splash is on screen.
        _append_startup_phase(self.startup_log_path, "Importing main UI")
        from pandora_legacy_v4_1_1 import PandoraApp
        _append_startup_phase(self.startup_log_path, "Main UI import complete")

        # The only facial provider is Babble 2.0.5. The environment preflight
        # validates its local ONNX model before the application is launched.
        try:
            _append_startup_phase(self.startup_log_path, "Constructing main window")
            window = PandoraApp()
            # PandoraApp is explicitly kept off-screen until every startup
            # registration step is complete. This prevents the black/blank
            # native rectangle seen on slower Windows PCs after the splash.
            window.setAttribute(Qt.WA_DontShowOnScreen, True)
            window.hide()
            window.pandora_core = self
            _append_startup_phase(self.startup_log_path, "Main window constructed")
        except Exception as error:
            _append_startup_phase(self.startup_log_path, f"FATAL constructing main window: {error!r}")
            self.log.exception("Main window construction failed")
            try:
                if splash is not None:
                    splash.close()
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.critical(
                    None,
                    "Pandora's Wave",
                    "Pandora no pudo completar el inicio.\n\n"
                    f"Se creó un registro de diagnóstico en:\n{self.startup_log_path}",
                )
            except Exception:
                pass
            return 2

        # 1.0.28: prewarm the Home IVY renderer while the minimal splash is
        # still the only visible top-level surface.  Previously Home was shown
        # first and Cubism/D3D11 then initialized from the hero's showEvent,
        # which could expose a large white Windows surface and a temporary
        # "Not responding" title even though startup later completed normally.
        #
        # This is intentionally readiness-driven rather than a longer sleep:
        # Pandora reveals Home only after IVY has produced a verified first
        # frame, or immediately after the optional renderer reports that it is
        # unavailable and the illustrated fallback will be used.
        try:
            _append_startup_phase(self.startup_log_path, "Prewarming IVY Home preview behind splash")
            window.ensurePolished()
            if window.layout() is not None:
                window.layout().activate()
            app.processEvents()
            hero = getattr(window, "eye_avatar", None)
            if hero is not None and hasattr(hero, "prepare_startup_preview"):
                ivy_ready, ivy_status = hero.prepare_startup_preview()
                _append_startup_phase(
                    self.startup_log_path,
                    f"IVY startup preview ready={bool(ivy_ready)} status={ivy_status}",
                )
                if ivy_ready:
                    self.log.info("IVY first frame prepared before Home reveal")
                else:
                    self.log.info("IVY prewarm will use fallback/late recovery: %s", ivy_status)
            app.processEvents()
        except Exception as error:
            # Live2D remains optional.  A presentation failure must never make
            # tracking, calibration or OSC unavailable.
            self.log.warning("IVY startup prewarm unavailable: %s", error)
            _append_startup_phase(self.startup_log_path, f"IVY prewarm fallback: {error!r}")

        app.aboutToQuit.connect(self.tracking.shutdown)
        if self._crash_log_handle is not None:
            app.aboutToQuit.connect(self._crash_log_handle.close)

        # Reveal the native window only after Pandora is ready to paint it.
        # By this point IVY has either delivered its first RGBA frame or the
        # Home hero has committed to its lightweight fallback surface.
        window.setAttribute(Qt.WA_DontShowOnScreen, False)
        window.show()
        app.processEvents()
        _append_startup_phase(self.startup_log_path, "Main window visible")
        if splash is not None:
            # Keep the brand visible long enough to be perceived, but do not
            # add a fixed delay when startup itself already took longer.
            minimum_visible_seconds = 1.60
            while (time.monotonic() - splash_started) < minimum_visible_seconds:
                app.processEvents()
                time.sleep(0.01)
            try:
                splash.finish(window)
            except Exception:
                splash.close()
        _append_startup_phase(self.startup_log_path, "Startup complete")
        return int(app.exec())
