import socket
import subprocess
from types import SimpleNamespace

import pytest

from blip.core import troubleshooter
from blip.core.oui_lookup import lookup_vendor


@pytest.mark.parametrize(
    ("mac_address", "expected"),
    [
        ("00:03:93:00:00:01", "Apple"),
        ("00:03:93:00:00:01".upper(), "Apple"),
        ("00-03-93-00-00-01", "Apple"),
        ("not-a-mac", "Unknown Vendor"),
    ],
)
def test_lookup_vendor_normalizes_mac_formats(
    mac_address: str, expected: str
) -> None:
    assert lookup_vendor(mac_address) == expected


def test_get_default_gateway_reads_route_table(monkeypatch) -> None:
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(
            stdout=(
                "Network Destination        Netmask          Gateway       Interface\n"
                "0.0.0.0                    0.0.0.0          192.168.1.1   192.168.1.10\n"
            )
        )

    monkeypatch.setattr(subprocess, "run", run)

    assert troubleshooter.get_default_gateway() == "192.168.1.1"
    assert calls[0][0] == ["route", "print", "-4"]
    assert calls[0][1]["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_quick_troubleshoot_reports_dns_fault(monkeypatch) -> None:
    monkeypatch.setattr(
        troubleshooter,
        "_check_adapter",
        lambda: {"connected": True, "interface": "Wi-Fi", "ip_address": "192.168.1.10"},
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: "192.168.1.1")

    def ping_metrics(address, count=4):
        return {
            "ip_address": address,
            "avg_latency_ms": 2.0,
            "max_latency_ms": 3.0,
            "packet_loss_pct": 0.0,
            "status": "Healthy",
        }

    monkeypatch.setattr(troubleshooter, "ping_metrics", ping_metrics)
    monkeypatch.setattr(
        socket,
        "gethostbyname",
        lambda _hostname: (_ for _ in ()).throw(socket.gaierror("DNS failed")),
    )

    result = troubleshooter.run_quick_troubleshoot()

    assert result["fault_layer"] == "dns"
    assert result["hops"]["gateway"]["reachable"] is True
    assert result["hops"]["internet"]["reachable"] is True
    assert result["hops"]["dns"]["resolved"] is False


@pytest.mark.parametrize("fault_layer", ["adapter", "router", "isp", "dns", "none"])
def test_quick_troubleshoot_classifies_all_fault_layers(
    monkeypatch, fault_layer: str
) -> None:
    monkeypatch.setattr(
        troubleshooter,
        "_check_adapter",
        lambda: {
            "connected": fault_layer != "adapter",
            "interface": "Wi-Fi",
            "ip_address": "192.168.1.10",
        },
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: "192.168.1.1")

    def ping_metrics(address: str, count: int = 4) -> dict[str, object]:
        lost = (
            (fault_layer == "router" and address == "192.168.1.1")
            or (
                fault_layer == "isp"
                and address in {"1.1.1.1", "8.8.8.8"}
            )
        )
        return {
            "ip_address": address,
            "avg_latency_ms": None if lost else 2.0,
            "max_latency_ms": None if lost else 3.0,
            "packet_loss_pct": 100.0 if lost else 0.0,
            "status": "Unreachable" if lost else "Healthy",
        }

    def resolve_hostname(_hostname: str) -> str:
        if fault_layer == "dns":
            raise socket.gaierror("DNS failed")
        return "142.250.72.14"

    monkeypatch.setattr(troubleshooter, "ping_metrics", ping_metrics)
    monkeypatch.setattr(socket, "gethostbyname", resolve_hostname)

    result = troubleshooter.run_quick_troubleshoot()

    assert result["fault_layer"] == fault_layer
    if fault_layer == "none":
        hops = result["hops"]
        assert hops["adapter"]["connected"] is True
        assert hops["gateway"]["reachable"] is True
        assert hops["internet"]["reachable"] is True
        assert hops["dns"]["resolved"] is True
