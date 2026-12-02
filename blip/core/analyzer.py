"""Analysis, status classification, and security recommendations."""

from __future__ import annotations

from math import isfinite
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


_PORT_ADVISORIES: dict[int, dict[str, str]] = {
    21: {
        "service": "FTP",
        "risk": "High",
        "plain_meaning": "This device may transfer files without protecting the login or data.",
        "fix_step": "Turn off FTP if you do not use it, or replace it with secure file transfer.",
    },
    22: {
        "service": "SSH",
        "risk": "Medium",
        "plain_meaning": "This is a remote sign-in service that should only be available to trusted users.",
        "fix_step": "Restrict SSH access to trusted devices and use strong, unique credentials.",
    },
    23: {
        "service": "Telnet",
        "risk": "High",
        "plain_meaning": "Anyone on your network may try to sign in, and the connection is not private.",
        "fix_step": "Turn off Telnet in the device or router settings.",
    },
    25: {
        "service": "SMTP",
        "risk": "Medium",
        "plain_meaning": "This service sends email and may be misused if it accepts untrusted connections.",
        "fix_step": "Allow email connections only from trusted devices and accounts.",
    },
    53: {
        "service": "DNS",
        "risk": "Info",
        "plain_meaning": "This device helps translate website names into network addresses.",
        "fix_step": "Nothing to do unless you do not recognize this device or service.",
    },
    80: {
        "service": "HTTP",
        "risk": "Medium",
        "plain_meaning": "A web page is available without an encrypted connection.",
        "fix_step": "Use HTTPS for the management page and limit access to your local network.",
    },
    135: {
        "service": "Microsoft RPC",
        "risk": "Medium",
        "plain_meaning": "Windows uses this service for remote system tasks on a network.",
        "fix_step": "Keep Windows up to date and allow this service only on trusted networks.",
    },
    139: {
        "service": "NetBIOS",
        "risk": "Medium",
        "plain_meaning": "This older Windows service shares device and file information on a network.",
        "fix_step": "Turn off NetBIOS if you do not need older Windows file sharing.",
    },
    443: {
        "service": "HTTPS",
        "risk": "Info",
        "plain_meaning": "A web page or service is available using an encrypted connection.",
        "fix_step": "Nothing to do unless you do not recognize this device or service.",
    },
    445: {
        "service": "SMB",
        "risk": "High",
        "plain_meaning": "This service shares files and printers and should not be exposed to untrusted networks.",
        "fix_step": "Turn off file sharing if you do not use it and keep Windows up to date.",
    },
    3306: {
        "service": "MySQL",
        "risk": "High",
        "plain_meaning": "A database service is accepting network connections.",
        "fix_step": "Restrict database access to the devices that need it.",
    },
    3389: {
        "service": "Remote Desktop",
        "risk": "High",
        "plain_meaning": "This device allows remote control of its Windows desktop.",
        "fix_step": "Turn off Remote Desktop if you do not use it and avoid exposing it to the internet.",
    },
    5900: {
        "service": "VNC",
        "risk": "High",
        "plain_meaning": "This service may allow someone to view or control the device remotely.",
        "fix_step": "Turn off VNC if you do not use it and protect any required access with a strong password.",
    },
    8080: {
        "service": "Alternate HTTP",
        "risk": "Medium",
        "plain_meaning": "A web page or management service is available on an alternate port.",
        "fix_step": "Check which app uses this service and limit it to trusted devices.",
    },
}

_ACTIVITY_LIMITS: tuple[tuple[str, str, float, float], ...] = (
    ("video_calls", "Video calls", 100, 1),
    ("online_gaming", "Online gaming", 50, 1),
    ("hd_streaming", "HD streaming", 150, 2),
    ("web_browsing", "Web browsing", 250, 5),
)


def _number(value: object) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _device_metric(device: dict[str, object], *keys: str) -> float | None:
    for key in keys:
        value = _number(device.get(key))
        if value is not None:
            return value
    return None


def _is_reachable(device: dict[str, object], packet_loss: float | None) -> bool:
    if device.get("host_up") is False:
        return False
    status = str(device.get("status", "")).strip().lower()
    return status != "unreachable" and (packet_loss is None or packet_loss < 100)


def _latency_points(latency_ms: float | None) -> float:
    if latency_ms is None or latency_ms < 0:
        return 0
    if latency_ms <= 50:
        return 100
    if latency_ms <= 100:
        return 80
    if latency_ms <= 150:
        return 60
    if latency_ms <= 250:
        return 40
    return 20


def _loss_points(packet_loss_pct: float) -> float:
    if packet_loss_pct <= 0:
        return 100
    if packet_loss_pct <= 1:
        return 90
    if packet_loss_pct <= 2:
        return 75
    if packet_loss_pct <= 5:
        return 50
    if packet_loss_pct <= 10:
        return 25
    return 0


def _readiness(
    average_latency: float | None,
    average_loss: float | None,
    device_count: int,
) -> dict[str, dict[str, str]]:
    activities: dict[str, dict[str, str]] = {}
    for key, title, latency_limit, loss_limit in _ACTIVITY_LIMITS:
        if (
            device_count == 0
            or average_latency is None
            or average_loss is None
        ):
            status = "Not ready"
            reason = f"No reachable device measurements are available for {title.lower()}."
        elif average_latency <= latency_limit and average_loss <= loss_limit:
            status = "Ready"
            reason = (
                f"{title} should work smoothly at {average_latency:.0f} ms average latency "
                f"and {average_loss:.1f}% packet loss."
            )
        elif average_latency <= latency_limit * 2 and average_loss <= loss_limit * 2:
            status = "Limited"
            reason = (
                f"{title} may have occasional interruptions at {average_latency:.0f} ms "
                f"average latency and {average_loss:.1f}% packet loss."
            )
        else:
            status = "Not ready"
            reason = (
                f"{title} may be unreliable at {average_latency:.0f} ms average latency "
                f"and {average_loss:.1f}% packet loss."
            )
        activities[key] = {"status": status, "reason": reason}
    return activities


def calculate_network_health(devices: list[dict[str, object]]) -> dict[str, object]:
    """Score avg latency (30%), max latency (20%), loss (25%), and reachability (25%)."""
    reachable: list[dict[str, object]] = []
    losses: list[float] = []
    averages: list[float] = []
    maximums: list[float] = []
    for device in devices:
        loss = _device_metric(device, "packet_loss_pct", "packet_loss")
        if loss is None:
            loss = 0.0
        loss = min(100.0, max(0.0, loss))
        losses.append(loss)
        if not _is_reachable(device, loss):
            continue
        reachable.append(device)
        average = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        if average is not None:
            averages.append(max(0.0, average))
        if maximum is None:
            maximum = average
        if maximum is not None:
            maximums.append(max(0.0, maximum))

    average_latency = mean(averages) if averages else None
    average_maximum = mean(maximums) if maximums else None
    average_loss = mean(losses) if losses else None
    device_count = len(devices)
    reachability_points = len(reachable) / device_count * 100 if device_count else 0
    loss_points = _loss_points(average_loss) if average_loss is not None else 0
    score = round(
        _latency_points(average_latency) * 0.30
        + _latency_points(average_maximum) * 0.20
        + loss_points * 0.25
        + reachability_points * 0.25
    )
    if score >= 85:
        label = "Excellent"
    elif score >= 70:
        label = "Good"
    elif score >= 50:
        label = "Fair"
    else:
        label = "Needs Attention"
    return {
        "score": int(score),
        "label": label,
        "activity_readiness": _readiness(average_latency, average_loss, device_count),
    }


def _normalize_mac(mac_address: object) -> str:
    if mac_address is None:
        return ""
    normalized = str(mac_address).strip().lower().replace("-", ":")
    return "" if normalized in {"unknown", "unknown mac", "n/a", "none"} else normalized


def flag_new_devices(
    devices: list[dict[str, object]], known_macs: set[str]
) -> list[dict[str, object]]:
    """Mark unseen MAC addresses, treating an empty profile set as first baseline."""
    normalized_known = {_normalize_mac(mac) for mac in known_macs}
    normalized_known.discard("")
    for device in devices:
        mac_address = _normalize_mac(device.get("mac_address"))
        device["is_new"] = bool(
            normalized_known and mac_address and mac_address not in normalized_known
        )
    return devices


def analyze_open_ports(open_ports: list[int]) -> list[dict[str, object]]:
    """Describe common open TCP ports with a risk and a practical next step."""
    advisories: list[dict[str, object]] = []
    for port in sorted(set(open_ports)):
        details = _PORT_ADVISORIES.get(
            port,
            {
                "service": "Unknown service",
                "risk": "Info",
                "plain_meaning": "An application is accepting connections on this port.",
                "fix_step": "Check which app uses this port and turn it off if you do not need it.",
            },
        )
        advisories.append(
            {
                "port": port,
                "service": details["service"],
                "risk": details["risk"],
                "plain_meaning": details["plain_meaning"],
                "fix_step": details["fix_step"],
            }
        )
    return advisories


def _trend_summary(
    health: dict[str, object],
    devices: list[dict[str, object]],
    previous_summary: dict[str, object] | None,
) -> str:
    if previous_summary is None:
        return "First recorded scan baseline."

    previous_score = _number(
        previous_summary.get("health_score", previous_summary.get("score"))
    )
    current_score = _number(health.get("score"))
    if previous_score is not None and current_score is not None:
        previous_score_int = round(previous_score)
        current_score_int = round(current_score)
        difference = current_score_int - previous_score_int
        if difference > 0:
            return (
                f"Network health improved by {difference} points "
                f"({previous_score_int} to {current_score_int})."
            )
        if difference < 0:
            return (
                f"Network health declined by {abs(difference)} points "
                f"({previous_score_int} to {current_score_int})."
            )
        return f"Network health is unchanged at {current_score_int}."

    comparisons: list[str] = []
    current_averages = [
        _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        for device in devices
        if _is_reachable(
            device,
            _device_metric(device, "packet_loss_pct", "packet_loss"),
        )
    ]
    current_losses = [
        _device_metric(device, "packet_loss_pct", "packet_loss") or 0.0
        for device in devices
    ]
    valid_averages = [value for value in current_averages if value is not None]
    current_latency = mean(valid_averages) if valid_averages else None
    current_loss = mean(current_losses) if current_losses else None
    for title, current, keys in (
        ("Average latency", current_latency, ("avg_latency", "avg_latency_ms")),
        ("Packet loss", current_loss, ("packet_loss", "packet_loss_pct")),
    ):
        previous = None
        for key in keys:
            previous = _number(previous_summary.get(key))
            if previous is not None:
                break
        if current is None or previous is None:
            continue
        if current < previous:
            direction = "improved"
        elif current > previous:
            direction = "increased"
        else:
            direction = "is unchanged"
        unit = " ms" if "latency" in title.lower() else "%"
        comparisons.append(
            f"{title} {direction} ({previous:g}{unit} to {current:g}{unit})"
        )
    if comparisons:
        return "; ".join(comparisons) + "."
    return "Previous scan found; no comparable health metrics are available."


def generate_action_plan(
    devices: list[dict[str, object]],
    previous_summary: dict[str, object] | None = None,
) -> dict[str, object]:
    """Summarize scan health and prioritize plain-English next steps."""
    health = calculate_network_health(devices)
    recommendations: list[dict[str, object]] = []

    for device in devices:
        address = str(device.get("ip_address") or "this device")
        identity = str(device.get("hostname") or address)
        loss = _device_metric(device, "packet_loss_pct", "packet_loss") or 0.0
        average = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        reachable = _is_reachable(device, loss)
        if not reachable:
            recommendations.append(
                {
                    "severity": "High",
                    "title": f"Device not responding: {identity}",
                    "explanation": f"{address} did not respond to the network check.",
                    "fix_step": f"Check that {identity} is powered on and connected to the network.",
                    "ip_address": address,
                }
            )
        elif loss > 0 or (average is not None and average >= 100) or (
            maximum is not None and maximum >= 250
        ):
            severity = (
                "High"
                if loss >= 10
                or (average is not None and average >= 250)
                or (maximum is not None and maximum >= 500)
                else "Medium"
            )
            if loss > 0:
                fix_step = "Restart your router, then scan again to check whether packet loss improves."
                explanation = f"{identity} is losing {loss:.1f}% of network checks."
            else:
                fix_step = f"Check the signal to {identity} and move it closer to the router if needed."
                latency = average if average is not None else maximum
                explanation = f"{identity} is responding slowly ({latency:.0f} ms)."
            recommendations.append(
                {
                    "severity": severity,
                    "title": f"Weak connection: {identity}",
                    "explanation": explanation,
                    "fix_step": fix_step,
                    "ip_address": address,
                }
            )

        if device.get("is_new"):
            recommendations.append(
                {
                    "severity": "Medium",
                    "title": f"Review new device: {identity}",
                    "explanation": f"{address} was not in the known-device baseline.",
                    "fix_step": (
                        f"Confirm {identity} belongs on your network, then give it a "
                        "recognizable nickname if it is yours."
                    ),
                    "ip_address": address,
                }
            )

        for advisory in analyze_open_ports(device.get("open_ports", []) or []):
            recommendations.append(
                {
                    "severity": advisory["risk"],
                    "title": f"{advisory['service']} open on {identity}",
                    "explanation": advisory["plain_meaning"],
                    "fix_step": advisory["fix_step"],
                    "ip_address": address,
                    "port": advisory["port"],
                }
            )

    recommendations.extend(
        [
            {
                "severity": "Info",
                "title": "Keep the router firewall enabled",
                "explanation": "A firewall helps block unwanted connections from outside your home.",
                "fix_step": "Leave the router firewall enabled and block unsolicited inbound traffic.",
            },
            {
                "severity": "Info",
                "title": "Use unique device passwords",
                "explanation": "Default or reused passwords make devices easier to access.",
                "fix_step": "Replace default device passwords with long, unique passwords.",
            },
        ]
    )

    severity_rank = {"High": 0, "Medium": 1, "Info": 2}
    recommendations.sort(key=lambda item: severity_rank.get(str(item["severity"]), 3))
    top_actions: list[str] = []
    for recommendation in recommendations:
        if recommendation["severity"] == "Info":
            continue
        action = str(recommendation["fix_step"])
        if action not in top_actions:
            top_actions.append(action)
        if len(top_actions) == 3:
            break

    return {
        "health": health,
        "top_actions": top_actions,
        "trend_summary": _trend_summary(health, devices, previous_summary),
        "recommendations": recommendations,
    }
