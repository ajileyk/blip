import socket
import threading
from types import SimpleNamespace

import pytest

from blip.core import scanner
from blip.core.oui_lookup import lookup_vendor
from blip.core.scanner import discover_devices, validate_scan_network


def _ipv4_address(address: str, netmask: str = "255.255.255.0") -> SimpleNamespace:
    return SimpleNamespace(family=socket.AF_INET, address=address, netmask=netmask)


def _mock_local_interfaces(
    monkeypatch,
    addresses: dict[str, list[SimpleNamespace]],
    stats: dict[str, SimpleNamespace],
    route_ip: str,
) -> list[tuple[str, int]]:
    connections: list[tuple[str, int]] = []

    class RouteSocket:
        def __enter__(self) -> "RouteSocket":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def connect(self, destination: tuple[str, int]) -> None:
            connections.append(destination)

        def getsockname(self) -> tuple[str, int]:
            return route_ip, 0

    monkeypatch.setattr(scanner.psutil, "net_if_addrs", lambda: addresses)
    monkeypatch.setattr(scanner.psutil, "net_if_stats", lambda: stats)
    monkeypatch.setattr(scanner.socket, "socket", lambda *_args: RouteSocket())
    return connections


def test_local_network_info_prefers_wifi_over_radmin_vpn(monkeypatch) -> None:
    addresses = {
        "Radmin VPN": [_ipv4_address("26.9.36.136", "255.0.0.0")],
        "Wi-Fi": [_ipv4_address("192.168.1.15")],
    }
    stats = {
        "Radmin VPN": SimpleNamespace(isup=True),
        "Wi-Fi": SimpleNamespace(isup=True),
    }

    connections = _mock_local_interfaces(
        monkeypatch, addresses, stats, "192.168.1.15"
    )

    info = scanner.get_local_network_info()

    assert info.ip_address == "192.168.1.15"
    assert info.interface == "Wi-Fi"
    assert info.subnet == "192.168.1.0/24"
    assert connections == [("1.1.1.1", 80)]


def test_local_network_info_deprioritizes_private_vpn_interface(monkeypatch) -> None:
    addresses = {
        "Radmin VPN": [_ipv4_address("10.26.9.136")],
        "Wi-Fi": [_ipv4_address("192.168.1.15")],
    }
    stats = {
        "Radmin VPN": SimpleNamespace(isup=True),
        "Wi-Fi": SimpleNamespace(isup=True),
    }
    _mock_local_interfaces(monkeypatch, addresses, stats, "10.26.9.136")

    info = scanner.get_local_network_info()

    assert info.ip_address == "192.168.1.15"
    assert info.interface == "Wi-Fi"


def test_local_network_info_ignores_down_interface(monkeypatch) -> None:
    addresses = {
        "Wi-Fi": [_ipv4_address("192.168.1.15")],
        "Ethernet": [_ipv4_address("192.168.1.20")],
    }
    stats = {
        "Wi-Fi": SimpleNamespace(isup=False),
        "Ethernet": SimpleNamespace(isup=True),
    }
    _mock_local_interfaces(monkeypatch, addresses, stats, "192.168.1.15")

    info = scanner.get_local_network_info()

    assert info.ip_address == "192.168.1.20"
    assert info.interface == "Ethernet"


def test_local_network_info_uses_gateway_when_route_probe_fails(monkeypatch) -> None:
    addresses = {"Wi-Fi": [_ipv4_address("192.168.1.15")]}
    stats = {"Wi-Fi": SimpleNamespace(isup=True)}
    connections: list[tuple[str, int]] = []

    class RouteSocket:
        def __enter__(self) -> "RouteSocket":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def connect(self, destination: tuple[str, int]) -> None:
            connections.append(destination)
            if destination[0] == "1.1.1.1":
                raise OSError("route probe unavailable")

        def getsockname(self) -> tuple[str, int]:
            return "192.168.1.15", 0

    from blip.core import troubleshooter

    monkeypatch.setattr(scanner.psutil, "net_if_addrs", lambda: addresses)
    monkeypatch.setattr(scanner.psutil, "net_if_stats", lambda: stats)
    monkeypatch.setattr(scanner.socket, "socket", lambda *_args: RouteSocket())
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: "192.168.1.1")

    info = scanner.get_local_network_info()

    assert info.ip_address == "192.168.1.15"
    assert connections == [("1.1.1.1", 80), ("192.168.1.1", 80)]


def test_private_subnet_is_valid() -> None:
    assert str(validate_scan_network("192.168.1.0/24")) == "192.168.1.0/24"


def test_public_subnet_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_scan_network("8.8.8.0/24")


def test_ping_host_falls_back_to_windows_ping_after_permission_error(monkeypatch) -> None:
    calls = []

    def icmp_ping(*_args, **_kwargs):
        raise PermissionError("ICMP requires permission")

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout="Reply from 192.168.1.4: bytes=32 time=12.5ms TTL=128",
        )

    monkeypatch.setattr(scanner, "icmp_ping", icmp_ping)
    monkeypatch.setattr(scanner.subprocess, "run", run)

    assert scanner.ping_host("192.168.1.4", timeout=0.25) == 12.5
    assert calls[0][0] == ["ping", "-n", "1", "-w", "250", "192.168.1.4"]
    assert calls[0][1]["creationflags"] == getattr(
        scanner.subprocess, "CREATE_NO_WINDOW", 0
    )


def test_ping_host_returns_none_on_windows_unreachable_exit_zero(monkeypatch) -> None:
    def icmp_ping(*_args, **_kwargs):
        raise PermissionError("ICMP requires permission")

    def run(_command, **_kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout="Reply from 192.168.1.1: Destination host unreachable.",
        )

    monkeypatch.setattr(scanner, "icmp_ping", icmp_ping)
    monkeypatch.setattr(scanner.subprocess, "run", run)

    assert scanner.ping_host("192.168.1.99", timeout=0.25) is None


def test_ping_host_parses_windows_sub_millisecond_latency(monkeypatch) -> None:
    def icmp_ping(*_args, **_kwargs):
        raise PermissionError("ICMP requires permission")

    def run(_command, **_kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout="Reply from 192.168.1.1: bytes=32 time<1ms TTL=64",
        )

    monkeypatch.setattr(scanner, "icmp_ping", icmp_ping)
    monkeypatch.setattr(scanner.subprocess, "run", run)

    latency = scanner.ping_host("192.168.1.1", timeout=0.25)
    assert latency is not None
    assert 0.0 < latency <= 1.0


def test_ping_metrics_keeps_unreachable_latencies_none(monkeypatch) -> None:
    monkeypatch.setattr(scanner, "ping_host", lambda *_args, **_kwargs: None)

    metrics = scanner.ping_metrics("192.168.1.44", count=2, timeout=0.25)
    assert metrics["avg_latency_ms"] is None
    assert metrics["max_latency_ms"] is None
    assert metrics["packet_loss_pct"] == 100.0
    assert metrics["status"] == "Unreachable"


@pytest.mark.parametrize("target", ["8.8.8.8", "127.0.0.1", "169.254.10.20"])
def test_scan_ports_rejects_non_private_lan_ip(target: str) -> None:
    with pytest.raises(ValueError, match="private IPv4"):
        scanner.scan_ports(target)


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
        scanner, "_local_mac_addresses", lambda: {"192.168.1.1": "11:22:33:44:55:66"}
    )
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
    assert devices[0]["mac_address"] == "11:22:33:44:55:66"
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
    progress: list[tuple[int, int, int]] = []

    assert discover_devices(
        "192.168.1.0/24",
        cancel_event=cancel_event,
        progress_cb=lambda *args: progress.append(args),
    ) == []
    assert progress == []


def test_discovery_refreshes_arp_for_unknown_mac_and_rejects_multicast(monkeypatch) -> None:
    from blip.core import troubleshooter

    with pytest.raises(ValueError, match="private IPv4"):
        validate_scan_network("224.0.0.0/24")

    arp_calls = 0

    def staged_arp() -> dict[str, str]:
        nonlocal arp_calls
        arp_calls += 1
        return {} if arp_calls == 1 else {"192.168.1.2": "00:03:93:00:00:01"}

    monkeypatch.setattr(scanner, "arp_lookup", staged_arp)
    monkeypatch.setattr(scanner, "_local_mac_addresses", lambda: {})
    monkeypatch.setattr(
        scanner, "get_local_network_info", lambda: SimpleNamespace(ip_address="192.168.1.1")
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: None)
    monkeypatch.setattr(scanner, "_hostname", lambda _address: "Unknown")
    monkeypatch.setattr(
        scanner,
        "ping_metrics",
        lambda address, count, timeout: {
            "avg_latency_ms": 5.0,
            "max_latency_ms": 5.0,
            "packet_loss_pct": 0.0,
            "status": "Healthy",
        }
        if address == "192.168.1.2"
        else {
            "avg_latency_ms": None,
            "max_latency_ms": None,
            "packet_loss_pct": 100.0,
            "status": "Unreachable",
        },
    )

    devices = discover_devices("192.168.1.0/30")

    assert len(devices) == 1
    assert devices[0]["mac_address"] == "00:03:93:00:00:01"
    assert devices[0]["vendor"] == "Apple"


def test_scan_all_device_ports_skips_unreachable_and_emits_progress(monkeypatch) -> None:
    scanned_calls: list[str] = []

    def fake_scan_ports(ip_address: str, **_kwargs) -> list[int]:
        scanned_calls.append(ip_address)
        return [80, 443] if ip_address == "192.168.1.1" else [22]

    monkeypatch.setattr(scanner, "scan_ports", fake_scan_ports)
    devices = [
        {"ip_address": "192.168.1.1", "status": "Healthy", "packet_loss_pct": 0.0},
        {"ip_address": "192.168.1.2", "status": "Slow", "packet_loss_pct": 0.0},
        {"ip_address": "192.168.1.3", "status": "Unreachable", "packet_loss_pct": 100.0},
        {"ip_address": "192.168.1.4", "status": "Healthy", "packet_loss_pct": 100.0},
    ]
    progress_events: list[tuple[int, int, str]] = []

    result = scanner.scan_all_device_ports(
        devices,
        progress_cb=lambda completed, total, ip: progress_events.append((completed, total, ip)),
    )

    assert set(scanned_calls) == {"192.168.1.1", "192.168.1.2"}
    assert result == {"192.168.1.1": [80, 443], "192.168.1.2": [22]}
    assert devices[0]["open_ports"] == [80, 443]
    assert devices[1]["open_ports"] == [22]
    assert devices[2]["open_ports"] == []
    assert devices[3]["open_ports"] == []
    assert sorted(progress_events) == [(1, 2, progress_events[0][2]), (2, 2, progress_events[1][2])] or len(progress_events) == 2


def test_scan_all_device_ports_stops_when_cancelled(monkeypatch) -> None:
    monkeypatch.setattr(
        scanner,
        "scan_ports",
        lambda *_args, **_kwargs: pytest.fail("cancelled port sweep must not scan hosts"),
    )
    cancel_event = threading.Event()
    cancel_event.set()
    devices = [{"ip_address": "192.168.1.1", "status": "Healthy", "packet_loss_pct": 0.0}]

    assert scanner.scan_all_device_ports(devices, cancel_event=cancel_event) == {}
