"""Thread-safe registry for present and future IVY devices."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from threading import RLock
from time import monotonic
from typing import Any

from .event_bus import EventBus


class DeviceType(StrEnum):
    UNKNOWN = "unknown"
    LEFT_EYE = "left_eye"
    RIGHT_EYE = "right_eye"
    MOUTH = "mouth"


@dataclass(slots=True)
class DeviceRecord:
    device_id: str
    device_type: DeviceType = DeviceType.UNKNOWN
    name: str = ""
    ip: str = ""
    firmware: str = ""
    hardware: str = ""
    last_seen: float = field(default_factory=monotonic)
    metadata: dict[str, Any] = field(default_factory=dict)


class DeviceRegistry:
    ADDED = "device.added"
    UPDATED = "device.updated"
    REMOVED = "device.removed"

    def __init__(self, events: EventBus | None = None) -> None:
        self._events = events or EventBus()
        self._devices: dict[str, DeviceRecord] = {}
        self._lock = RLock()

    def upsert(self, device: DeviceRecord) -> DeviceRecord:
        with self._lock:
            existed = device.device_id in self._devices
            stored = replace(device, last_seen=monotonic())
            self._devices[stored.device_id] = stored
        self._events.publish(self.UPDATED if existed else self.ADDED, stored)
        return stored

    def get(self, device_id: str) -> DeviceRecord | None:
        with self._lock:
            return self._devices.get(device_id)

    def all(self, device_type: DeviceType | None = None) -> tuple[DeviceRecord, ...]:
        with self._lock:
            values = tuple(self._devices.values())
        if device_type is None:
            return values
        return tuple(device for device in values if device.device_type == device_type)

    def remove(self, device_id: str) -> DeviceRecord | None:
        with self._lock:
            device = self._devices.pop(device_id, None)
        if device is not None:
            self._events.publish(self.REMOVED, device)
        return device

    def prune(self, max_age_seconds: float) -> tuple[DeviceRecord, ...]:
        now = monotonic()
        expired = [d.device_id for d in self.all() if now - d.last_seen > max_age_seconds]
        return tuple(device for device_id in expired if (device := self.remove(device_id)) is not None)
