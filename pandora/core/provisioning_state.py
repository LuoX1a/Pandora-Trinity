"""Pure provisioning decisions shared by Pandora's USB workflow and tests.

The important invariant is that Wi-Fi reachability is never treated as proof
that credentials are missing.  Credentials belong to a physical IVY identity;
temporary USB probe failures and Wi-Fi reconnects must not re-arm a write.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
from typing import Mapping, Any, Iterable


class ProvisioningAction(str, Enum):
    WRITE_CREDENTIALS = "write_credentials"
    WAIT_WIFI = "wait_wifi"
    WAIT_RUNTIME = "wait_runtime"
    READY = "ready"
    HOLD = "hold"


def credentials_sha256(ssid: str, password: str) -> str:
    payload = str(ssid).encode("utf-8") + b"\0" + str(password).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def device_identity(device: Mapping[str, Any]) -> str:
    """Return the most stable available physical identity for an IVY."""
    for key in ("module_uid", "chip_id", "serial_number"):
        value = str(device.get(key) or "").strip()
        if value:
            return value
    module = str(device.get("module") or "PANDORA_DEVICE").strip().upper()
    eye_id = str(device.get("eye_id") if device.get("eye_id") is not None else "")
    return f"legacy:{module}:{eye_id}"


def stored_credentials_match(device: Mapping[str, Any], ssid: str, password: str) -> bool:
    if not bool(device.get("configured")):
        return False
    expected_hash = credentials_sha256(ssid, password)
    stored_hash = str(device.get("credential_sha256") or "").strip().lower()
    if stored_hash:
        return stored_hash == expected_hash
    # Firmware before IVY Core 1.6.0 did not expose a credential hash.  Matching
    # its SSID is the safe non-destructive choice; the explicit "enter again"
    # action remains available for a changed password on that legacy firmware.
    return str(device.get("ssid") or "") == str(ssid)


def detached_identities(
    attachment_ports: Mapping[str, str], current_ports: Iterable[str]
) -> set[str]:
    """Return identities whose physical COM port is truly absent."""
    present = {str(port).upper() for port in current_ports}
    return {
        str(identity)
        for identity, port in attachment_ports.items()
        if str(port).upper() not in present
    }


def runtime_confirmation_satisfied(runtime_alive: bool, now: float, deadline: float) -> bool:
    """Discovery/video wins; a bounded signed-USB fallback prevents deadlock."""
    return bool(runtime_alive) or float(now) >= float(deadline)


def disconnect_is_stable(missing_since: float, now: float, grace_seconds: float = 2.2) -> bool:
    """Debounce USB re-enumeration before ending an attachment lifecycle."""
    return float(now) - float(missing_since) >= float(grace_seconds)


@dataclass(frozen=True)
class ProvisioningDecision:
    action: ProvisioningAction
    reason: str


def decide_provisioning(
    device: Mapping[str, Any],
    ssid: str,
    password: str,
    *,
    write_locked: bool = False,
    runtime_alive: bool = False,
    force_write: bool = False,
) -> ProvisioningDecision:
    """Choose the next action without mutating device or session state."""
    same_credentials = stored_credentials_match(device, ssid, password)
    configured = bool(device.get("configured"))
    wifi_connected = bool(device.get("wifi_connected"))

    if force_write and not write_locked:
        return ProvisioningDecision(ProvisioningAction.WRITE_CREDENTIALS, "explicit_user_request")
    if configured and same_credentials:
        if not wifi_connected:
            return ProvisioningDecision(ProvisioningAction.WAIT_WIFI, "firmware_auto_reconnect")
        if runtime_alive:
            return ProvisioningDecision(ProvisioningAction.READY, "runtime_confirmed")
        return ProvisioningDecision(ProvisioningAction.WAIT_RUNTIME, "wifi_confirmed")
    if write_locked:
        return ProvisioningDecision(ProvisioningAction.HOLD, "one_write_per_usb_attachment")
    return ProvisioningDecision(ProvisioningAction.WRITE_CREDENTIALS, "missing_or_different_credentials")
