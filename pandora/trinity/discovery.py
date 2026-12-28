"""Strict, dependency-free discovery parsing for the Trinity IVY MKIV appliance.

Only the observed source IP may become a public camera host. Never use URL or
credentials advertised by an untrusted LAN packet. A separate HTTP /info probe
must confirm an advertised unit before connecting video.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

DISCOVERY_QUERY = b"PANDORA_DISCOVER/1"
TRINITY_SOURCE_IDS = ("mouth", "eye1", "eye2")


def ivy_mjpeg_url(host: str) -> str:
    """IVY modules each serve their own MJPEG stream on a dedicated port."""
    return f"http://{host}:81/stream"


def safe_lan_ip(ip: str) -> str | None:
    try:
        address = ipaddress.ip_address(str(ip))
        if isinstance(address, ipaddress.IPv4Address) and address.is_private and not (
            address.is_loopback or address.is_link_local or address.is_multicast or address.is_unspecified
        ):
            return str(address)
    except ValueError:
        pass
    return None


def is_trinity_announcement(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    if payload.get("protocol") != "PANDORA_HELLO":
        return False
    if payload.get("product") != "TRINITY":
        return False
    if not str(payload.get("device_id", "")).startswith("IVY-MK4-"):
        return False
    capabilities = payload.get("capabilities") or {}
    return isinstance(capabilities, dict) and capabilities.get("public_video") is True


def normalize_trinity(payload: dict, source_ip: str) -> dict | None:
    """Only accept a complete, non-credential-bearing, three-camera manifest."""
    host = safe_lan_ip(source_ip)
    if not host or not is_trinity_announcement(payload):
        return None
    sources = payload.get("sources")
    if not isinstance(sources, list) or len(sources) > 12:
        return None
    source_map = {}
    for source in sources:
        if not isinstance(source, dict):
            continue
        name = source.get("id")
        if name not in TRINITY_SOURCE_IDS or source.get("present") is not True:
            continue
        stream = source.get("stream") or {}
        if not isinstance(stream, dict):
            continue
        # Never trust external URLs; only the public path on the discovered host.
        path = stream.get("public_endpoint")
        expected = f"/api/v1/public/streams/{name}.mjpeg"
        if path != expected:
            continue
        source_map[name] = {
            "id": name,
            "path": expected,
            "url": f"http://{host}{expected}",
            "usb_route": str(source.get("usb_route", ""))[:16],
        }
    if any(source not in source_map for source in TRINITY_SOURCE_IDS):
        return None
    return {
        "host": host,
        "id": str(payload["device_id"])[:64],
        "name": str(payload.get("device_name") or "Pandora IVY MKIV")[:64],
        "firmware": str(payload.get("firmware_version", ""))[:24],
        "connected": payload.get("connected") is True,
        "sources": source_map,
    }
