"""Lifecycle manager for Pandora face-tracking providers."""
from __future__ import annotations

from threading import RLock
from typing import Iterable

import numpy as np

from pandora.core.logger import get_logger
from .face_frame import FaceFrame
from .provider_base import FaceTrackingProvider, ProviderDiagnostics


class TrackingRuntimeManager:
    """Owns providers without depending on any concrete tracking engine."""

    def __init__(self) -> None:
        self._providers: dict[str, FaceTrackingProvider] = {}
        self._active_name: str | None = None
        self._lock = RLock()
        self.log = get_logger("tracking.runtime")

    def register(self, provider: FaceTrackingProvider, make_active: bool = False) -> None:
        with self._lock:
            self._providers[provider.name] = provider
            if make_active or self._active_name is None:
                self._active_name = provider.name
        self.log.info("Provider registered: %s", provider.name)

    def initialize(self, provider_name: str | None = None) -> ProviderDiagnostics:
        provider = self._resolve(provider_name)
        self.log.info("[%s] Initializing provider", provider.name)
        report = provider.initialize()
        self.log.info("[%s] %s", provider.name, report.message)
        return report

    def process(self, frame: np.ndarray) -> FaceFrame:
        provider = self._resolve(None)
        return provider.process(frame)

    def diagnostics(self, provider_name: str | None = None) -> ProviderDiagnostics:
        return self._resolve(provider_name).diagnostics()

    def providers(self) -> Iterable[str]:
        with self._lock:
            return tuple(self._providers.keys())

    @property
    def active_provider(self) -> FaceTrackingProvider | None:
        with self._lock:
            return self._providers.get(self._active_name) if self._active_name else None

    def set_active(self, provider_name: str) -> None:
        with self._lock:
            if provider_name not in self._providers:
                raise KeyError(f"Provider no registrado: {provider_name}")
            self._active_name = provider_name
        self.log.info("Active provider: %s", provider_name)

    def shutdown(self) -> None:
        with self._lock:
            providers = tuple(self._providers.values())
        for provider in providers:
            try:
                provider.shutdown()
                self.log.info("[%s] Provider stopped", provider.name)
            except Exception:
                self.log.exception("[%s] Error during shutdown", provider.name)

    def _resolve(self, provider_name: str | None) -> FaceTrackingProvider:
        with self._lock:
            name = provider_name or self._active_name
            provider = self._providers.get(name) if name else None
        if provider is None:
            raise RuntimeError("No hay un proveedor de tracking registrado")
        return provider
