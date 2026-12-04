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

    monkeypatch.setattr(
        troubleshooter,
        "get_local_network_info",
        lambda: troubleshooter.NetworkInfo("192.168.1.10", "192.168.1.0/24", "Wi-Fi"),
    )

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(
            stdout=(
                "Network Destination        Netmask          Gateway       Interface  Metric\n"
                "0.0.0.0                    0.0.0.0          192.168.1.1   192.168.1.10     35\n"
            )
        )

    monkeypatch.setattr(subprocess, "run", run)

    assert troubleshooter.get_default_gateway() == "192.168.1.1"
    assert calls[0][0] == ["route", "print", "-4", "0.0.0.0"]
    assert calls[0][1]["encoding"] == "utf-8"
    assert calls[0][1]["errors"] == "replace"
    assert calls[0][1]["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_get_default_gateway_ignores_radmin_vpn_and_picks_lowest_metric_wifi(monkeypatch) -> None:
    monkeypatch.setattr(
        troubleshooter,
        "get_local_network_info",
        lambda: troubleshooter.NetworkInfo("192.168.254.103", "192.168.254.0/24", "Wi-Fi"),
    )

    route_output = "\n".join(
        [
            "Active Routes:",
            "Network Destination        Netmask          Gateway       Interface  Metric",
            "          0.0.0.0          0.0.0.0         26.0.0.1     26.9.36.136      5",
            "          0.0.0.0          0.0.0.0    192.168.254.1  192.168.254.103    55",
            "          0.0.0.0          0.0.0.0  192.168.254.254  192.168.254.103    35",
            "Persistent Routes:",
            "          0.0.0.0          0.0.0.0         26.0.0.1  Default",
        ]
    )

    def run(command, **_kwargs):
        if command[:2] == ["route", "print"]:
            return SimpleNamespace(stdout=route_output)
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(subprocess, "run", run)

    assert troubleshooter.get_default_gateway() == "192.168.254.254"


def test_get_default_gateway_ipconfig_fallback_scoped_to_lan_adapter(monkeypatch) -> None:
    vpn_only_route = (
        "Active Routes:\n"
        "Network Destination        Netmask          Gateway       Interface  Metric\n"
        "          0.0.0.0          0.0.0.0         26.0.0.1     26.9.36.136      5\n"
    )
    ipconfig_output = "\n".join(
        [
            "Windows IP Configuration",
            "",
            "Ethernet adapter Radmin VPN:",
            "",
            "   Connection-specific DNS Suffix  . :",
            "   IPv4 Address. . . . . . . . . . . : 26.9.36.136",
            "   Subnet Mask . . . . . . . . . . . : 255.0.0.0",
            "   Default Gateway . . . . . . . . . : 26.0.0.1",
            "",
            "Wireless LAN adapter Wi-Fi:",
            "",
            "   Connection-specific DNS Suffix  . :",
            "   IPv4 Address. . . . . . . . . . . : 192.168.254.103",
            "   Subnet Mask . . . . . . . . . . . : 255.255.255.0",
            "   Default Gateway . . . . . . . . . : fe80::1%14",
            "                                       192.168.254.254",
        ]
    )

    def run(command, **_kwargs):
        if command[:2] == ["route", "print"]:
            return SimpleNamespace(stdout=vpn_only_route)
        if command == ["ipconfig"]:
            return SimpleNamespace(stdout=ipconfig_output)
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(
        troubleshooter,
        "get_local_network_info",
        lambda: troubleshooter.NetworkInfo("192.168.254.103", "192.168.254.0/24", "Wi-Fi"),
    )
    assert troubleshooter.get_default_gateway() == "192.168.254.254"

    # Also verify subnet fallback when interface name is unavailable ("unknown").
    monkeypatch.setattr(
        troubleshooter,
        "get_local_network_info",
        lambda: troubleshooter.NetworkInfo("192.168.254.103", "192.168.254.0/24", "unknown"),
    )
    assert troubleshooter.get_default_gateway() == "192.168.254.254"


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
            (fault_layer == "router" and address in {"192.168.1.1", "1.1.1.1", "8.8.8.8"})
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


@pytest.mark.parametrize(
    ("wan_up", "dns_up", "expected_fault"),
    [
        (False, False, "isp"),
        (True, False, "dns"),
        (True, True, "none"),
    ],
)
def test_probe_wan_connectivity_classifies_wan_and_dns_states(
    monkeypatch, wan_up: bool, dns_up: bool, expected_fault: str
) -> None:
    monkeypatch.setattr(
        troubleshooter,
        "_check_adapter",
        lambda: {"connected": True, "interface": "Wi-Fi", "ip_address": "192.168.1.10"},
    )
    monkeypatch.setattr(
        troubleshooter,
        "ping_metrics",
        lambda address, count=1, timeout=0.65: {
            "ip_address": address,
            "avg_latency_ms": 14.0 if wan_up else None,
            "max_latency_ms": 14.0 if wan_up else None,
            "packet_loss_pct": 0.0 if wan_up else 100.0,
            "status": "Healthy" if wan_up else "Unreachable",
        },
    )
    monkeypatch.setattr(
        troubleshooter,
        "_resolve_dns_bounded",
        lambda _host, timeout=0.65: (dns_up, "142.250.72.14" if dns_up else None),
    )

    status = troubleshooter.probe_wan_connectivity()
    assert status == {
        "internet_reachable": wan_up,
        "dns_resolved": dns_up if wan_up else False,
        "fault_layer": expected_fault,
    }


def test_quick_troubleshoot_hop2_timeout_with_internet_up_gives_non_contradictory_verdict(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        troubleshooter,
        "_check_adapter",
        lambda: {"connected": True, "interface": "Wi-Fi", "ip_address": "192.168.254.103"},
    )
    monkeypatch.setattr(troubleshooter, "get_default_gateway", lambda: "192.168.254.254")
    monkeypatch.setattr(
        troubleshooter,
        "ping_metrics",
        lambda address, count=4: (
            {
                "ip_address": address,
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100.0,
                "status": "Unreachable",
            }
            if address == "192.168.254.254"
            else {
                "ip_address": address,
                "avg_latency_ms": 14.0,
                "max_latency_ms": 18.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
            }
        ),
    )
    monkeypatch.setattr(socket, "gethostbyname", lambda _host: "142.250.72.14")

    result = troubleshooter.run_quick_troubleshoot()

    assert result["fault_layer"] == "none"
    assert result["hops"]["gateway"]["reachable"] is False
    assert result["hops"]["internet"]["reachable"] is True
    assert result["hops"]["dns"]["resolved"] is True
    assert "internet is working" in result["verdict_title"].lower()
    assert "icmp" in result["verdict_title"].lower()
    assert "ap isolation" in result["explanation"].lower()
    combined = " ".join(
        [result["verdict_title"], result["explanation"], *result["recommended_actions"]]
    ).lower()
    assert "router power" not in combined
