"""Analysis, status classification, and security recommendations."""

from __future__ import annotations

from statistics import mean
from typing import Iterable


def classify_status(
    avg_latency_ms: float | None = None,
    packet_loss_pct: float = 0,
    host_up: bool = True,
) -> str:
    """Classify a device using the FR-9 latency and loss thresholds."""
    if not host_up or packet_loss_pct >= 100:
        return "Unreachable"
    if packet_loss_pct > 0 or (avg_latency_ms is not None and avg_latency_ms >= 100):
        return "Slow"
    return "Healthy"


def calculate_statistics(results: Iterable[dict[str, object]]) -> dict[str, float]:
    """Calculate average latency and packet loss for ping results."""
    rows = list(results)
    latencies = [
        float(row["latency_ms"])
        for row in rows
        if row.get("latency_ms") is not None
    ]
    losses = [float(row.get("packet_loss", row.get("packet_loss_pct", 0))) for row in rows]
    return {
        "average_latency_ms": mean(latencies) if latencies else 0.0,
        "average_packet_loss": mean(losses) if losses else 0.0,
    }


def security_recommendations(
    devices: Iterable[dict[str, object]], known_devices: set[str] | None = None
) -> list[str]:
    """Generate scan-driven alerts plus baseline hardening guidance."""
    include_baseline = known_devices is None
    known_devices = known_devices or set()
    recommendations: list[str] = []
    for device in devices:
        address = str(device.get("ip_address", "unknown"))
        loss = float(device.get("packet_loss_pct", device.get("packet_loss", 0)) or 0)
        latency = device.get("avg_latency_ms", device.get("latency_ms"))
        if address not in known_devices:
            recommendations.append(f"Review unknown device: {address}")
        if loss >= 100:
            recommendations.append(f"Host unreachable; verify power and network path: {address}")
        elif loss > 0:
            recommendations.append(f"Investigate packet loss ({loss:.0f}%): {address}")
        if latency is not None and float(latency) >= 100:
            recommendations.append(f"Investigate high latency ({float(latency):.0f} ms): {address}")
        for port in device.get("open_ports", []) or []:
            if int(port) in {23, 445, 3389}:
                names = {23: "Telnet", 445: "SMB", 3389: "RDP"}
                recommendations.append(
                    f"Review risky open port {port} ({names[int(port)]}) on {address}."
                )
    if include_baseline:
        recommendations.extend(
            [
                "Enable the router firewall and block unsolicited inbound WAN traffic.",
                "Use unique, long administrator passwords and change default router/device credentials.",
            ]
        )
    return recommendations
