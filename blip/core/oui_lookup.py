"""Offline IEEE OUI registry lookup, randomized-MAC detection, and multicast checks."""

from __future__ import annotations

from functools import lru_cache
import json
import re

from .paths import get_resource_root


_NON_HEX_RE = re.compile(r"[^0-9A-Fa-f]")


@lru_cache(maxsize=1)
def _load_registry() -> tuple[str | None, dict[str, str]]:
    """Load the prebuilt IEEE OUI JSON once from the bundled resource root."""
    path = get_resource_root() / "blip" / "data" / "oui.json"
    if not path.is_file():
        return None, {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None, {}
    if not isinstance(raw, dict):
        return None, {}
    built_raw = raw.get("built")
    built = str(built_raw).strip() if isinstance(built_raw, str) and built_raw.strip() else None
    raw_entries = raw.get("entries")
    if not isinstance(raw_entries, dict):
        return built, {}
    entries: dict[str, str] = {}
    for key, value in raw_entries.items():
        prefix = _NON_HEX_RE.sub("", str(key or "")).upper()
        vendor = str(value or "").strip()
        if prefix in {prefix} and len(prefix) in {6, 7, 9} and vendor:
            entries[prefix] = vendor
    return built, entries


def clear_oui_registry_cache() -> None:
    """Clear the cached IEEE OUI registry (intended for tests)."""
    _load_registry.cache_clear()


def get_oui_registry_meta() -> dict[str, object]:
    """Return build date and entry count for the bundled IEEE OUI registry."""
    built, entries = _load_registry()
    return {"built": built, "count": len(entries)}


def lookup_vendor_info(
    mac_address: str | None,
    user_override: str | None = None,
) -> dict[str, object]:
    """Inspect a MAC address using user override, IEEE bit rules, and longest prefix match."""
    if isinstance(user_override, str):
        cleaned_override = user_override.strip()
        if cleaned_override and cleaned_override.casefold() != "unknown vendor":
            return {"vendor": cleaned_override, "source": "user", "randomized": False}

    hex_mac = _NON_HEX_RE.sub("", str(mac_address or "")).upper()
    if len(hex_mac) != 12:
        return {"vendor": None, "source": "invalid", "randomized": False}

    first_octet = int(hex_mac[:2], 16)
    # Check I/G multicast bit (0x01) and broadcast before U/L randomized bit (0x02) since 0xFF sets both.
    if (first_octet & 0x01) or hex_mac == "FFFFFFFFFFFF":
        return {"vendor": None, "source": "multicast", "randomized": False}

    if first_octet & 0x02:
        return {
            "vendor": "Private Wi-Fi address",
            "source": "private",
            "randomized": True,
        }

    _, entries = _load_registry()
    for prefix_len in (9, 7, 6):
        matched = entries.get(hex_mac[:prefix_len])
        if matched:
            return {"vendor": matched, "source": "ieee", "randomized": False}

    return {"vendor": None, "source": "unknown", "randomized": False}


def lookup_vendor(mac_address: str | None) -> str:
    """Return a known vendor for a MAC address, or ``Unknown Vendor``."""
    info = lookup_vendor_info(mac_address)
    return str(info["vendor"] or "Unknown Vendor")
