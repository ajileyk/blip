import threading
from types import SimpleNamespace

import pytest

from blip.core import scanner
from blip.core.oui_lookup import lookup_vendor
from blip.core.scanner import discover_devices, validate_scan_network


def test_private_subnet_is_valid() -> None:
    assert str(validate_scan_network("192.168.1.0/24")) == "192.168.1.0/24"


def test_public_subnet_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_scan_network("8.8.8.0/24")


@pytest.mark.parametrize(
    ("mac_address", "expected"),
    [
        ("00:03:93:00:00:01", "Apple"),
        ("00-03-93-00-00-01", "Apple"),
        ("not-a-mac", "Unknown Vendor"),
        (None, "Unknown Vendor"),
    ],
)
def test_lookup_vendor(mac_address: str | None, expected: str) -> None:
    assert lookup_vendor(mac_address) == expected


def test_discovery_emits_progress_and_enriches_devices(monkeypatch) -> None:
    from blip.core import troubleshooter

    monkeypatch.setattr(scanner, "arp_lookup", lambda: {
        "192.168.1.2": "00:03:93:00:00:01"
    })
    monkeypatch.setattr(
        scanner, "get_local_network_info", lambda: SimpleNamespace(ip_address="192.168.1.1")
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: "192.168.1.2")
    monkeypatch.setattr(scanner, "_hostname", lambda _address: "host")
    monkeypatch.setattr(
        scanner,
        "ping_metrics",
        lambda address, count, timeout: {
            "avg_latency_ms": 1.0,
            "max_latency_ms": 1.0,
            "packet_loss_pct": 0.0,
            "status": "Healthy",
        },
    )
    progress: list[tuple[int, int, int]] = []

    devices = discover_devices("192.168.1.0/30", progress_cb=lambda *args: progress.append(args))

    assert [device["ip_address"] for device in devices] == [
        "192.168.1.1",
        "192.168.1.2",
    ]
    assert devices[0]["device_role"] == "This PC"
    assert devices[1]["device_role"] == "Main Router"
    assert devices[1]["vendor"] == "Apple"
    assert sorted(progress) == [(1, 2, 1), (2, 2, 2)]


def test_discovery_does_not_schedule_when_cancelled(monkeypatch) -> None:
    from blip.core import troubleshooter

    monkeypatch.setattr(scanner, "arp_lookup", lambda: {})
    monkeypatch.setattr(
        scanner, "get_local_network_info", lambda: SimpleNamespace(ip_address="192.168.1.1")
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: None)
    monkeypatch.setattr(
        scanner,
        "ping_metrics",
        lambda *_args: pytest.fail("cancelled scan must not schedule host checks"),
    )
    cancel_event = threading.Event()
    cancel_event.set()

    assert discover_devices("192.168.1.0/24", cancel_event=cancel_event) == []
