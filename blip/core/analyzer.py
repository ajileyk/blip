"""Analysis and rule-based recommendations for scan results."""

from __future__ import annotations

from statistics import mean
from typing import Iterable


def calculate_statistics(results: Iterable[dict[str, object]]) -> dict[str, float]:
    """Calculate average latency and packet loss for ping results."""
    rows = list(results)
    latencies = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]
    losses = [float(row.get("packet_loss", 0)) for row in rows]
    return {
        "average_latency_ms": mean(latencies) if latencies else 0.0,
        "average_packet_loss": mean(losses) if losses else 0.0,
    }


def security_recommendations(
    devices: Iterable[dict[str, object]], known_devices: set[str] | None = None
) -> list[str]:
    """Return simple recommendations for unknown or unhealthy devices."""
    known_devices = known_devices or set()
    recommendations = []
    for device in devices:
        address = str(device.get("ip_address", "unknown"))
        if address not in known_devices:
            recommendations.append(f"Review unknown device: {address}")
        if float(device.get("packet_loss", 0)) > 20:
            recommendations.append(f"Investigate high packet loss: {address}")
    return recommendations
