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
        value
        for row in rows
        if (value := _device_metric(row, "latency_ms", "avg_latency_ms", "avg_latency"))
        is not None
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
            cause = "offline"
            reason = f"No reachable replies yet (needs under {latency_limit:.0f} ms)."
        elif average_latency <= latency_limit and average_loss <= loss_limit:
            status = "Ready"
            cause = "ok"
            reason = f"Needs under {latency_limit:.0f} ms, you have {round(average_latency)} ms."
        elif average_latency <= latency_limit * 2 and average_loss <= loss_limit * 2:
            status = "Limited"
            if average_loss > loss_limit and average_latency <= latency_limit:
                cause = "loss"
                reason = f"Needs ≤{loss_limit:g}% loss, you have {average_loss:.1f}%."
            elif average_latency > latency_limit and average_loss <= loss_limit:
                cause = "latency"
                reason = f"Needs under {latency_limit:.0f} ms, you have {round(average_latency)} ms."
            else:
                cause = "latency"
                reason = (
                    f"Needs under {latency_limit:.0f} ms & ≤{loss_limit:g}% loss "
                    f"({round(average_latency)} ms, {average_loss:.1f}%)."
                )
        else:
            status = "Not ready"
            if average_loss > loss_limit * 2 and average_latency <= latency_limit * 2:
                cause = "loss"
                reason = f"Needs ≤{loss_limit:g}% loss, you have {average_loss:.1f}%."
            else:
                cause = "latency"
                reason = f"Needs under {latency_limit:.0f} ms, you have {round(average_latency)} ms."
        activities[key] = {"status": status, "reason": reason, "cause": cause}
    return activities


def _factor_scores_for_cap(devices: list[dict[str, object]]) -> dict[str, int]:
    """Compute lightweight 0-100 factor scores matching the 5 dashboard radar axes."""
    if not devices:
        return {}
    reachable_latencies: list[float] = []
    reachable_maximums: list[float] = []
    spreads: list[float] = []
    losses: list[float] = []
    unreachable = 0
    health_weight = 0.0
    high_ports = 0
    medium_ports = 0
    new_devices = 0
    for device in devices:
        raw_loss = _device_metric(device, "packet_loss_pct", "packet_loss")
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        avg = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        if avg is not None and avg < 0.0:
            avg = 0.0
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        if maximum is not None and maximum < 0.0:
            maximum = 0.0
        reachable = _is_reachable(device, loss)
        losses.append(100.0 if not reachable else loss)
        status = str(device.get("status", "")).strip().lower()
        if not reachable:
            unreachable += 1
        elif status == "slow" or loss > 0.0 or (avg is not None and avg >= 100.0):
            health_weight += 0.5
        else:
            health_weight += 1.0
        if reachable and avg is not None:
            resolved_max = max(avg, maximum) if maximum is not None else avg
            reachable_latencies.append(avg)
            reachable_maximums.append(resolved_max)
            spreads.append(max(0.0, resolved_max - avg))
        for advisory in analyze_open_ports(device.get("open_ports", []) or []):
            if advisory["risk"] == "High":
                high_ports += 1
            elif advisory["risk"] == "Medium":
                medium_ports += 1
        if device.get("is_new"):
            new_devices += 1

    reachable_count = len(devices) - unreachable
    avg_lat = mean(reachable_latencies) if reachable_latencies else None
    if avg_lat is None:
        speed = 0
    elif avg_lat <= 10.0:
        speed = 100
    elif avg_lat <= 25.0:
        speed = round(max(0.0, min(100.0, 100.0 - (avg_lat - 10.0) * (5.0 / 15.0))))
    elif avg_lat <= 50.0:
        speed = round(max(0.0, min(100.0, 95.0 - (avg_lat - 25.0) * (15.0 / 25.0))))
    elif avg_lat <= 100.0:
        speed = round(max(0.0, min(100.0, 80.0 - (avg_lat - 50.0) * (30.0 / 50.0))))
    elif avg_lat <= 250.0:
        speed = round(max(0.0, min(100.0, 50.0 - (avg_lat - 100.0) * (50.0 / 150.0))))
    else:
        speed = 0

    if not spreads:
        stability = 0
    else:
        eff_spread = mean(spreads) * 0.5 + max(spreads) * 0.5
        if eff_spread <= 10.0:
            spread_score = 100.0 - eff_spread * 0.5
        elif eff_spread <= 30.0:
            spread_score = 95.0 - (eff_spread - 10.0) * 0.75
        elif eff_spread <= 100.0:
            spread_score = 80.0 - (eff_spread - 30.0) * (45.0 / 70.0)
        else:
            spread_score = max(0.0, 35.0 - (eff_spread - 100.0) * 0.35)
        spike_penalty = min(30.0, max(0.0, max(reachable_maximums) - 80.0) * 0.15)
        stability = round(max(0.0, min(100.0, spread_score - spike_penalty)))

    if reachable_count == 0:
        packet_loss = 0
    else:
        eff_loss = mean(losses) * 0.6 + max(losses) * 0.4
        if eff_loss <= 0.0:
            packet_loss = 100
        elif eff_loss <= 1.0:
            packet_loss = round(max(0.0, min(100.0, 100.0 - eff_loss * 15.0)))
        elif eff_loss <= 5.0:
            packet_loss = round(max(0.0, min(100.0, 85.0 - (eff_loss - 1.0) * (35.0 / 4.0))))
        elif eff_loss <= 15.0:
            packet_loss = round(max(0.0, min(100.0, 50.0 - (eff_loss - 5.0) * (30.0 / 10.0))))
        elif eff_loss < 30.0:
            packet_loss = round(max(0.0, min(100.0, 20.0 - (eff_loss - 15.0) * (20.0 / 15.0))))
        else:
            packet_loss = 0

    device_health = round(max(0.0, min(100.0, health_weight / len(devices) * 100.0)))
    security = round(max(0.0, min(100.0, 100.0 - high_ports * 25.0 - medium_ports * 10.0 - new_devices * 15.0)))
    return {
        "speed": speed,
        "stability": stability,
        "packet_loss": packet_loss,
        "device_health": device_health,
        "security": security,
    }


def apply_critical_factor_cap(
    score: float | int,
    factor_scores: dict[str, int] | None = None,
) -> tuple[str, str, bool]:
    """Return (label, tone, was_capped), capping 'Good'/'Excellent' to 'Fair' if any factor < 50%."""
    label, tone = score_band(score)
    if factor_scores and any(value < 50 for value in factor_scores.values()):
        if float(score) >= 75.0:
            return "Fair", "warn", True
    return label, tone, False


def calculate_network_health(
    devices: list[dict[str, object]],
    radar_axes: dict[str, int] | None = None,
) -> dict[str, object]:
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
    factors = radar_axes if radar_axes is not None else _factor_scores_for_cap(devices)
    # Cap ratings at Fair when any factor drops below 50% so critical faults aren't masked by averages.
    label, tone, capped = apply_critical_factor_cap(score, factors)
    return {
        "score": int(score),
        "label": label,
        "tone": tone,
        "capped_by_critical_factor": capped,
        "activity_readiness": _readiness(average_latency, average_loss, device_count),
    }


def score_band(score: float | int) -> tuple[str, str]:
    """Map a 0-100 health score to its unified label and semantic tone."""
    numeric = float(score)
    if numeric >= 90.0:
        return "Excellent", "ok"
    if numeric >= 75.0:
        return "Good", "ok"
    if numeric >= 50.0:
        return "Fair", "warn"
    return "Poor", "bad"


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
    # Skip flagging when no baseline exists yet so the user's first scan doesn't mark every home device unfamiliar.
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


_PLACEHOLDER_DEVICE_NAMES = frozenset({
    "",
    "-",
    "—",
    "n/a",
    "unknown",
    "unknown host",
    "unknown vendor",
    "unknown oui",
    "unknown device",
})


def resolve_device_name(device: dict[str, object]) -> str:
    """Return the best human-readable name for a device, never 'Unknown'."""
    # Walk identity fields down to "Unnamed device" so raw placeholder strings never surface in the UI.
    for field in ("nickname", "device_name", "hostname", "vendor", "ip_address"):
        candidate = str(device.get(field) or "").strip()
        if candidate.lower() not in _PLACEHOLDER_DEVICE_NAMES:
            return candidate
    return "Unnamed device"


def generate_action_plan(
    devices: list[dict[str, object]],
    previous_summary: dict[str, object] | None = None,
) -> dict[str, object]:
    """Summarize scan health and prioritize plain-English next steps."""
    health = calculate_network_health(devices)
    recommendations: list[dict[str, object]] = []

    for device in devices:
        address = str(device.get("ip_address") or "this device")
        identity = resolve_device_name(device)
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
