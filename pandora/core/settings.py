"""Atomic JSON settings storage with dotted-key access."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "application": {"version": "1.5.4e"},
    "logging": {"level": "INFO"},
    "preview": {"connect_timeout": 3.0, "read_timeout": 5.0},
    "devices": {"stale_after_seconds": 15.0},
    "mouth": {"enabled": True, "roi": None, "provider": "XVERSEVRFaceTracking"},
}


class SettingsManager:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = RLock()
        self._data = deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        with self._lock:
            if self.path.exists():
                try:
                    loaded = json.loads(self.path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        self._merge(self._data, loaded)
                except (OSError, json.JSONDecodeError):
                    pass
            else:
                self.save()

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            temporary.write_text(
                json.dumps(self._data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporary.replace(self.path)

    def get(self, dotted_key: str, default: Any = None) -> Any:
        with self._lock:
            value: Any = self._data
            for part in dotted_key.split("."):
                if not isinstance(value, dict) or part not in value:
                    return default
                value = value[part]
            return deepcopy(value)

    def set(self, dotted_key: str, value: Any, save: bool = True) -> None:
        parts = dotted_key.split(".")
        with self._lock:
            target = self._data
            for part in parts[:-1]:
                target = target.setdefault(part, {})
                if not isinstance(target, dict):
                    raise ValueError(f"Cannot create setting below non-object key: {part}")
            target[parts[-1]] = deepcopy(value)
            if save:
                self.save()

    def as_dict(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._data)

    @classmethod
    def _merge(cls, base: dict[str, Any], incoming: dict[str, Any]) -> None:
        for key, value in incoming.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                cls._merge(base[key], value)
            else:
                base[key] = deepcopy(value)
