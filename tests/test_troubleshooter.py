import socket
import subprocess
from types import SimpleNamespace

from blip.core import troubleshooter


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
