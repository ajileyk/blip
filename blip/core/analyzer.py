"""Canonical network analysis, scoring, readiness, and security ground truth."""

from __future__ import annotations

from collections.abc import Mapping
from math import isfinite
import re
from statistics import mean
from typing import Iterable


RADAR_AXES: tuple[tuple[str, str], ...] = (
    ("speed", "Speed"),
    ("stability", "Stability"),
    ("packet_loss", "Packet loss"),
    ("device_health", "Device health"),
    ("security", "Security"),
)

_EMPTY_RADAR_SUMMARIES: dict[str, str] = {
    "speed": "Run a scan to measure average response speed.",
    "stability": "Run a scan to measure latency spikes and jitter.",
    "packet_loss": "Run a scan to check for dropped network checks.",
    "device_health": "Run a scan to check how many devices are healthy.",
    "security": "Run a scan to check for new devices and risky open ports.",
}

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


def _number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _device_metric(device: object, *keys: str) -> float | None:
    for key in keys:
        raw = (
            device.get(key)
            if isinstance(device, Mapping)
            else getattr(device, key, None)
        )
        value = _number(raw)
        if value is not None:
            return value
    return None


def _clamp_score(value: float) -> int:
    return int(round(max(0.0, min(100.0, value))))


def _normalize_ports(raw_ports: object) -> list[int]:
    if not isinstance(raw_ports, (list, tuple, set)):
        return []
    ports: list[int] = []
    for port in raw_ports:
        try:
            parsed = int(port)
        except (TypeError, ValueError):
            continue
        if 0 < parsed <= 65535:
            ports.append(parsed)
    return sorted(set(ports))


def _normalize_mac(mac_address: object) -> str:
    if mac_address is None:
        return ""
    normalized = str(mac_address).strip().lower().replace("-", ":")
    return "" if normalized in {"unknown", "unknown mac", "n/a", "none"} else normalized


def _canonical_mac_upper(mac_address: object) -> str:
    norm = _normalize_mac(mac_address)
    return norm.upper() if re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", norm) else ""


def _device_finding_id(device: Mapping[str, object]) -> str:
    mac = _canonical_mac_upper(device.get("mac_address"))
    if mac:
        return mac
    ip = str(device.get("ip_address") or "").strip()
    return ip or "unknown"


def _normalize_expected_set(expected_findings: Iterable[str] | None) -> set[str]:
    if not expected_findings:
        return set()
    normalized: set[str] = set()
    for item in expected_findings:
        cleaned = str(item or "").strip()
        if cleaned:
            normalized.add(cleaned)
            normalized.add(cleaned.casefold())
    return normalized


def _is_finding_expected(
    key: str,
    expected_set: set[str],
    *,
    alt_keys: Iterable[str] = (),
) -> bool:
    if not expected_set:
        return False
    if key in expected_set or key.casefold() in expected_set:
        return True
    for candidate in alt_keys:
        cleaned = str(candidate or "").strip()
        if cleaned and (cleaned in expected_set or cleaned.casefold() in expected_set):
            return True
    return False


def _is_reachable(device: object, packet_loss: float | None = None) -> bool:
    host_up = (
        device.get("host_up")
        if isinstance(device, Mapping)
        else getattr(device, "host_up", None)
    )
    if host_up is False:
        return False
    raw_status = (
        device.get("status", "")
        if isinstance(device, Mapping)
        else getattr(device, "status", "")
    )
    status = str(raw_status or "").strip().lower()
    if status == "unreachable":
        return False
    return packet_loss is None or packet_loss < 100


def _normalize_wan_status(wan_status: object) -> dict[str, object]:
    if not isinstance(wan_status, Mapping):
        return {
            "internet_reachable": None,
            "dns_resolved": None,
            "fault_layer": None,
        }
    internet_raw = wan_status.get("internet_reachable", wan_status.get("wan_reachable"))
    dns_raw = wan_status.get("dns_resolved")
    fault_raw = wan_status.get("fault_layer")
    internet = None if internet_raw is None else bool(internet_raw)
    dns = None if dns_raw is None else bool(dns_raw)
    fault = str(fault_raw).strip().lower() if fault_raw else None
    if fault in {"adapter", "router", "isp"} and internet is None:
        internet = False
    if fault == "dns" and dns is None:
        internet = True if internet is None else internet
        dns = False
    return {
        "internet_reachable": internet,
        "dns_resolved": dns,
        "fault_layer": fault,
    }


def _split_steps(text: str) -> list[str]:
    cleaned = str(text or "").strip()
    if not cleaned:
        return ["Review this device's settings and re-run a scan to confirm."]
    parts = [item.strip() for item in re.split(r"(?<=[.!?])\s+", cleaned) if item.strip()]
    return parts or [cleaned]


def classify_status(
    avg_latency_ms: float | None = None,
    packet_loss_pct: float = 0,
    host_up: bool = True,
) -> str:
    """Classify a device using latency and loss thresholds."""
    if not host_up or packet_loss_pct >= 100:
        return "Unreachable"
    if packet_loss_pct > 0 or (avg_latency_ms is not None and avg_latency_ms >= 100):
        return "Slow"
    return "Healthy"


def calculate_statistics(
    results: Iterable[dict[str, object]],
) -> dict[str, float | None]:
    """Calculate average reachable latency and packet loss without coercing missing latency to 0."""
    rows = list(results)
    latencies: list[float] = []
    losses: list[float] = []
    for row in rows:
        raw_loss = _device_metric(row, "packet_loss", "packet_loss_pct")
        reachable = _is_reachable(row, raw_loss)
        if not reachable:
            losses.append(100.0)
            continue
        loss_val = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        losses.append(loss_val)
        value = _device_metric(row, "latency_ms", "avg_latency_ms", "avg_latency")
        if value is not None:
            latencies.append(max(0.0, value))
    return {
        "average_latency_ms": mean(latencies) if latencies else None,
        "average_packet_loss": mean(losses) if losses else None,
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
        loss = _device_metric(device, "packet_loss_pct", "packet_loss") or 0.0
        latency = _device_metric(device, "avg_latency_ms", "latency_ms")
        if address not in known_devices:
            recommendations.append(f"Review unknown device: {address}")
        if not _is_reachable(device, loss):
            recommendations.append(f"Host unreachable; verify power and network path: {address}")
        elif loss > 0:
            recommendations.append(f"Investigate packet loss ({loss:.0f}%): {address}")
        if _is_reachable(device, loss) and latency is not None and latency >= 100:
            recommendations.append(f"Investigate high latency ({latency:.0f} ms): {address}")
        for port in _normalize_ports(device.get("open_ports")):
            if port in {23, 445, 3389}:
                names = {23: "Telnet", 445: "SMB", 3389: "RDP"}
                recommendations.append(
                    f"Review risky open port {port} ({names[port]}) on {address}."
                )
    if include_baseline:
        recommendations.extend(
            [
                "Enable the router firewall and block unsolicited inbound WAN traffic.",
                "Use unique, long administrator passwords and change default router/device credentials.",
            ]
        )
    return recommendations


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


def _speed_score(avg_latency_ms: float | None) -> int:
    if avg_latency_ms is None:
        return 0
    if avg_latency_ms <= 10.0:
        return 100
    if avg_latency_ms <= 25.0:
        return _clamp_score(100.0 - (avg_latency_ms - 10.0) * (5.0 / 15.0))
    if avg_latency_ms <= 50.0:
        return _clamp_score(95.0 - (avg_latency_ms - 25.0) * (15.0 / 25.0))
    if avg_latency_ms <= 100.0:
        return _clamp_score(80.0 - (avg_latency_ms - 50.0) * (30.0 / 50.0))
    if avg_latency_ms <= 250.0:
        return _clamp_score(50.0 - (avg_latency_ms - 100.0) * (50.0 / 150.0))
    return 0


def _stability_score(
    avg_spread_ms: float | None,
    worst_spread_ms: float | None,
    worst_max_ms: float | None,
) -> int:
    if avg_spread_ms is None or worst_spread_ms is None or worst_max_ms is None:
        return 0
    effective_spread = avg_spread_ms * 0.5 + worst_spread_ms * 0.5
    if effective_spread <= 10.0:
        spread_score = 100.0 - effective_spread * 0.5
    elif effective_spread <= 30.0:
        spread_score = 95.0 - (effective_spread - 10.0) * 0.75
    elif effective_spread <= 100.0:
        spread_score = 80.0 - (effective_spread - 30.0) * (45.0 / 70.0)
    else:
        spread_score = max(0.0, 35.0 - (effective_spread - 100.0) * 0.35)
    spike_penalty = min(30.0, max(0.0, worst_max_ms - 80.0) * 0.15)
    return _clamp_score(spread_score - spike_penalty)


def _packet_loss_score(
    avg_loss_pct: float | None,
    worst_loss_pct: float | None,
    reachable_count: int,
) -> int:
    if avg_loss_pct is None or worst_loss_pct is None or reachable_count == 0:
        return 0
    effective_loss = avg_loss_pct * 0.6 + worst_loss_pct * 0.4
    if effective_loss <= 0.0:
        return 100
    if effective_loss <= 1.0:
        return _clamp_score(100.0 - effective_loss * 15.0)
    if effective_loss <= 5.0:
        return _clamp_score(85.0 - (effective_loss - 1.0) * (35.0 / 4.0))
    if effective_loss <= 15.0:
        return _clamp_score(50.0 - (effective_loss - 5.0) * (30.0 / 10.0))
    if effective_loss < 30.0:
        return _clamp_score(20.0 - (effective_loss - 15.0) * (20.0 / 15.0))
    return 0


def infer_device_type(device: dict[str, object]) -> str:
    """Infer a display category from role, hostname/vendor patterns, and open ports."""
    role = str(device.get("device_role") or "").strip().lower()
    if any(token in role for token in ("router", "gateway", "access point")):
        return "router"

    identity = " ".join(
        str(device.get(key, ""))
        for key in ("device_role", "hostname", "vendor", "vendor_override", "nickname")
    ).casefold()
    identity = re.sub(r"[^a-z0-9]+", " ", identity)
    padded = f" {identity} "

    categories = (
        ("router", ("router", "gateway", "access point", "ubiquiti", "mikrotik", "openwrt", "asuswrt", "eero", "orbi")),
        ("phone", ("phone", "iphone", "ipad", "android", "mobile", "galaxy", "pixel", "oneplus", "redmi", "oppo", "vivo", "realme")),
        ("tv", ("television", "smart tv", "tv", "roku", "chromecast", "fire tv", "apple tv", "bravia", "webos", "tizen")),
        ("iot", ("camera", "printer", "thermostat", "smart", "sensor", "speaker", "plug", "esp", "espressif", "tuya", "sonoff", "shelly", "hue", "echo", "alexa", "ring", "nest", "laserjet", "officejet", "deskjet", "epson", "brother", "canon")),
        ("laptop", ("this pc", "laptop", "notebook", "computer", "desktop", "windows pc", "macbook", "imac", "thinkpad", "latitude", "inspiron", "pavilion", "surface", "workstation")),
    )
    for device_type, keywords in categories:
        if any(f" {keyword} " in padded for keyword in keywords):
            return device_type

    ports = set(_normalize_ports(device.get("open_ports")))
    if 62078 in ports:
        return "phone"
    if ports & {9100, 631, 554}:
        return "iot"
    return "unknown"


def _evaluate_radar_and_metrics(
    devices: list[dict[str, object]],
    expected_set: set[str] | None = None,
) -> tuple[dict[str, int], dict[str, dict[str, object]], dict[str, object]]:
    """Compute canonical 5-axis scores, descriptions, and reachable-only summary metrics."""
    resolved_expected = expected_set if expected_set is not None else set()
    if not devices:
        empty_scores = {key: 0 for key, _ in RADAR_AXES}
        empty_details = {
            key: {"label": label, "score": 0, "summary": _EMPTY_RADAR_SUMMARIES[key]}
            for key, label in RADAR_AXES
        }
        empty_metrics: dict[str, object] = {
            "device_count": 0,
            "reachable_count": 0,
            "slow_count": 0,
            "unreachable_count": 0,
            "avg_latency_ms": None,
            "max_latency_ms": None,
            "packet_loss_pct": None,
            "spread_ms": None,
            "new_devices_count": 0,
            "risk_count": 0,
            "is_self_only": False,
        }
        return empty_scores, empty_details, empty_metrics

    reachable_latencies: list[float] = []
    reachable_maximums: list[float] = []
    jitter_spreads: list[float] = []
    losses: list[float] = []
    healthy_count = 0
    slow_count = 0
    unreachable_count = 0
    health_weight_sum = 0.0
    high_risk_ports = 0
    medium_risk_ports = 0
    active_new_devices = 0
    total_new_devices = 0
    risk_devices = 0
    reachable_roles: set[str] = set()

    for device in devices:
        raw_loss = _device_metric(device, "packet_loss_pct", "packet_loss")
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        avg = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        if avg is not None and avg < 0.0:
            avg = 0.0
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        if maximum is not None and maximum < 0.0:
            maximum = 0.0

        status = str(device.get("status", "")).strip().lower()
        reachable = _is_reachable(device, raw_loss)
        losses.append(100.0 if not reachable else loss)

        device_is_slow_or_down = False
        if not reachable:
            unreachable_count += 1
            device_is_slow_or_down = True
        else:
            reachable_roles.add(str(device.get("device_role") or "").strip().lower())
            if status == "slow" or loss > 0.0 or (avg is not None and avg >= 100.0):
                slow_count += 1
                health_weight_sum += 0.5
                device_is_slow_or_down = True
            else:
                healthy_count += 1
                health_weight_sum += 1.0

        if reachable and avg is not None:
            resolved_max = max(avg, maximum) if maximum is not None else avg
            reachable_latencies.append(avg)
            reachable_maximums.append(resolved_max)
            jitter_spreads.append(max(0.0, resolved_max - avg))

        dev_id = _device_finding_id(device)
        mac = _canonical_mac_upper(device.get("mac_address"))
        ip = str(device.get("ip_address") or "").strip()

        device_has_risky_port = False
        for advisory in analyze_open_ports(_normalize_ports(device.get("open_ports"))):
            port = int(advisory["port"])
            port_key = f"port:{dev_id}:{port}"
            alt_port_keys = [
                k
                for k in (
                    f"port:{ip}:{port}" if ip else "",
                    f"{ip}:{port}" if ip else "",
                    f"{mac}:{port}" if mac else "",
                )
                if k
            ]
            if _is_finding_expected(port_key, resolved_expected, alt_keys=alt_port_keys):
                continue
            if advisory["risk"] == "High":
                high_risk_ports += 1
                device_has_risky_port = True
            elif advisory["risk"] == "Medium":
                medium_risk_ports += 1
                device_has_risky_port = True

        if device.get("is_new"):
            total_new_devices += 1
            new_key = f"new:{dev_id}"
            alt_new = [f"new:{ip}"] if ip else []
            if not _is_finding_expected(new_key, resolved_expected, alt_keys=alt_new):
                active_new_devices += 1

        if device_is_slow_or_down or device_has_risky_port:
            risk_devices += 1

    reachable_count = len(devices) - unreachable_count
    is_self_only = reachable_count > 0 and reachable_roles == {"this pc"}
    avg_latency = (
        sum(reachable_latencies) / len(reachable_latencies)
        if reachable_latencies
        else None
    )
    avg_spread = (
        sum(jitter_spreads) / len(jitter_spreads) if jitter_spreads else None
    )
    worst_spread = max(jitter_spreads) if jitter_spreads else None
    worst_max = max(reachable_maximums) if reachable_maximums else None
    # Use the larger of per-device jitter or peak LAN spike above average so unstable hosts never read 0 ms.
    network_spread = (
        max(0.0, worst_max - avg_latency)
        if worst_max is not None and avg_latency is not None
        else None
    )
    reported_spread = (
        max(v for v in (worst_spread, network_spread) if v is not None)
        if (worst_spread is not None or network_spread is not None)
        else None
    )
    avg_loss = sum(losses) / len(losses)
    worst_loss = max(losses)

    speed = _speed_score(avg_latency)
    stability = _stability_score(avg_spread, worst_spread, worst_max)
    packet_loss = _packet_loss_score(avg_loss, worst_loss, reachable_count)
    device_health = _clamp_score(health_weight_sum / len(devices) * 100.0)
    security = _clamp_score(
        100.0
        - high_risk_ports * 25.0
        - medium_risk_ports * 10.0
        - active_new_devices * 15.0
    )

    scores = {
        "speed": speed,
        "stability": stability,
        "packet_loss": packet_loss,
        "device_health": device_health,
        "security": security,
    }
    loss_summary = (
        "0% of test messages were lost."
        if round(avg_loss, 1) == 0.0
        else (
            f"{avg_loss:.0f}% of test messages were lost."
            if avg_loss >= 1.0
            else f"{avg_loss:.1f}% of test messages were lost."
        )
    )
    security_parts: list[str] = []
    if high_risk_ports:
        security_parts.append(
            f"{high_risk_ports} high-risk {'port' if high_risk_ports == 1 else 'ports'}"
        )
    if medium_risk_ports:
        security_parts.append(
            f"{medium_risk_ports} medium-risk {'port' if medium_risk_ports == 1 else 'ports'}"
        )
    if active_new_devices:
        security_parts.append(
            f"{active_new_devices} new {'device' if active_new_devices == 1 else 'devices'}"
        )
    summaries = {
        "speed": (
            f"Replies average {round(avg_latency)} ms. Under 50 feels instant."
            if avg_latency is not None
            else "No reachable devices responded with latency measurements."
        ),
        "stability": (
            (
                f"Response times vary by up to {round(reported_spread)} ms."
                if round(reported_spread) > 5
                else f"All replies stayed steady within {round(reported_spread)} ms."
            )
            if reported_spread is not None
            else "No reachable latency stability data available."
        ),
        "packet_loss": (
            loss_summary
            if reachable_count
            else "All tested devices were unreachable (100% loss)."
        ),
        "device_health": (
            f"{healthy_count} of {len(devices)} "
            f"{'device' if len(devices) == 1 else 'devices'} responding normally."
        ),
        "security": (
            ", ".join(security_parts).capitalize() + " found."
            if security_parts
            else "No risky open ports found."
        ),
    }
    details = {
        key: {"label": label, "score": scores[key], "summary": summaries[key]}
        for key, label in RADAR_AXES
    }
    metrics = {
        "device_count": len(devices),
        "reachable_count": reachable_count,
        "slow_count": slow_count,
        "unreachable_count": unreachable_count,
        "avg_latency_ms": round(avg_latency, 2) if avg_latency is not None else None,
        "max_latency_ms": round(worst_max, 2) if worst_max is not None else None,
        "packet_loss_pct": round(avg_loss, 2),
        "spread_ms": round(reported_spread, 2) if reported_spread is not None else None,
        "new_devices_count": total_new_devices,
        "risk_count": risk_devices,
        "is_self_only": is_self_only,
    }
    return scores, details, metrics


def compute_radar_axes(
    devices: list[dict[str, object]],
    expected_findings: Iterable[str] | None = None,
) -> dict[str, int]:
    """Return normalized 0-100 scores for the five UI radar axes."""
    scores, _, _ = _evaluate_radar_and_metrics(
        list(devices), _normalize_expected_set(expected_findings)
    )
    return scores


def compute_radar_details(
    devices: list[dict[str, object]],
    expected_findings: Iterable[str] | None = None,
) -> dict[str, dict[str, object]]:
    """Return axis labels, clamped 0-100 scores, and factual summaries."""
    _, details, _ = _evaluate_radar_and_metrics(
        list(devices), _normalize_expected_set(expected_findings)
    )
    return details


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


def _readiness(
    average_latency: float | None,
    average_loss: float | None,
    device_count: int,
    *,
    reachable_count: int | None = None,
    is_self_only: bool = False,
    wan_status: dict[str, object] | None = None,
) -> dict[str, dict[str, str]]:
    wan = _normalize_wan_status(wan_status)
    internet_reachable = wan["internet_reachable"]
    dns_resolved = wan["dns_resolved"]
    effective_reachable = device_count if reachable_count is None else reachable_count

    activities: dict[str, dict[str, str]] = {}
    for key, _title, latency_limit, loss_limit in _ACTIVITY_LIMITS:
        if (
            device_count == 0
            or effective_reachable == 0
            or average_latency is None
            or average_loss is None
        ):
            status = "Not ready"
            cause = "offline"
            reason = f"No reachable replies yet (needs under {latency_limit:.0f} ms)."
        elif is_self_only:
            status = "Not ready"
            cause = "offline"
            reason = "No router or peer devices responded on this network."
        elif internet_reachable is False:
            status = "Not ready"
            cause = "wan"
            reason = "No internet connection (LAN only)."
        elif internet_reachable is True and dns_resolved is False:
            status = "Not ready"
            cause = "dns"
            reason = "No internet connection (DNS resolution failed)."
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


def _build_verdict(
    *,
    device_count: int,
    reachable_count: int,
    is_self_only: bool,
    wan: dict[str, object],
    factors: dict[str, int],
    average_latency: float | None,
    average_maximum: float | None,
    average_loss: float | None,
) -> str:
    if device_count == 0:
        return "No devices responded during this scan."
    if reachable_count == 0:
        return "None of the scanned devices responded to network checks."
    if is_self_only:
        return "Only this PC responded—no router or peer devices were detected."
    if wan["internet_reachable"] is False:
        return "Your router responded, but no internet connection was detected."
    if wan["internet_reachable"] is True and wan["dns_resolved"] is False:
        return "Internet probe responded, but DNS resolution failed."

    weak = sorted(
        (
            (key, score)
            for key, score in factors.items()
            if score is not None and score < 75
        ),
        key=lambda item: item[1],
    )
    if not weak:
        return "All connection and security checks look steady."

    def phrase(axis_key: str) -> str:
        if axis_key == "speed":
            return (
                f"Slow replies ({round(average_latency)} ms)"
                if average_latency is not None
                else "Slow device replies"
            )
        if axis_key == "stability":
            return (
                f"Latency spikes (up to {round(average_maximum)} ms)"
                if average_maximum is not None
                else "Unsteady reply spikes"
            )
        if axis_key == "packet_loss":
            if average_loss is not None:
                return f"Dropped checks ({average_loss:.1f}% loss)"
            return "Packet loss"
        if axis_key == "device_health":
            return "Unreachable or slow devices"
        return "Open ports or unfamiliar devices"

    primary = phrase(weak[0][0])
    if len(weak) == 1:
        verb = "need review" if weak[0][0] in {"security", "device_health"} else "are the main problem"
        return f"{primary} {verb}. Everything else looks fine."
    secondary = phrase(weak[1][0]).lower()
    return f"{primary} and {secondary} are the main issues."


def calculate_network_health(
    devices: list[dict[str, object]],
    radar_axes: dict[str, int] | None = None,
    expected_findings: Iterable[str] | None = None,
    wan_status: dict[str, object] | None = None,
) -> dict[str, object]:
    """Score network health cleanly, enforcing zero-host, self-only, WAN-down, and critical-factor invariants."""
    reachable: list[dict[str, object]] = []
    losses: list[float] = []
    averages: list[float] = []
    maximums: list[float] = []
    reachable_roles: set[str] = set()

    for device in devices:
        raw_loss = _device_metric(device, "packet_loss_pct", "packet_loss")
        reachable_flag = _is_reachable(device, raw_loss)
        if not reachable_flag:
            losses.append(100.0)
            continue
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        losses.append(loss)
        reachable.append(device)
        reachable_roles.add(str(device.get("device_role") or "").strip().lower())
        average = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        if average is not None:
            averages.append(max(0.0, average))
        resolved_max = max(average, maximum) if (average is not None and maximum is not None) else (
            maximum if maximum is not None else average
        )
        if resolved_max is not None:
            maximums.append(max(0.0, resolved_max))

    average_latency = mean(averages) if averages else None
    average_maximum = mean(maximums) if maximums else None
    average_loss = mean(losses) if losses else None
    device_count = len(devices)
    reachable_count = len(reachable)
    is_self_only = reachable_count > 0 and reachable_roles == {"this pc"}
    wan = _normalize_wan_status(wan_status)

    if device_count == 0 or reachable_count == 0:
        score = 0
    else:
        reachability_points = reachable_count / device_count * 100.0
        loss_points = _loss_points(average_loss) if average_loss is not None else 0.0
        score = round(
            _latency_points(average_latency) * 0.30
            + _latency_points(average_maximum) * 0.20
            + loss_points * 0.25
            + reachability_points * 0.25
        )

    factors = (
        radar_axes
        if radar_axes is not None
        else compute_radar_axes(devices, expected_findings=expected_findings)
    )
    capped_reason: str | None = None
    if is_self_only and score > 45:
        score = 45
        capped_reason = "self_only"
    elif is_self_only:
        capped_reason = "self_only"

    if (
        wan["internet_reachable"] is False
        or (wan["internet_reachable"] is True and wan["dns_resolved"] is False)
    ):
        if score > 55:
            score = 55
        capped_reason = capped_reason or (
            "wan_offline" if wan["internet_reachable"] is False else "dns_failed"
        )

    if device_count == 0 or reachable_count == 0:
        label, tone, capped = "Poor", "bad", False
    else:
        label, tone, capped = apply_critical_factor_cap(score, factors)
        if capped and capped_reason is None:
            capped_reason = "critical_factor"

    verdict = _build_verdict(
        device_count=device_count,
        reachable_count=reachable_count,
        is_self_only=is_self_only,
        wan=wan,
        factors=factors,
        average_latency=average_latency,
        average_maximum=max(maximums) if maximums else None,
        average_loss=average_loss,
    )
    readiness = _readiness(
        average_latency,
        average_loss,
        device_count,
        reachable_count=reachable_count,
        is_self_only=is_self_only,
        wan_status=wan,
    )
    return {
        "score": int(score),
        "label": label,
        "tone": tone,
        "capped_by_critical_factor": capped,
        "capped_reason": capped_reason,
        "is_self_only": is_self_only,
        "verdict": verdict,
        "activity_readiness": readiness,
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
    for port in _normalize_ports(open_ports):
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

    stats = calculate_statistics(devices)
    current_latency = _number(stats.get("average_latency_ms"))
    current_loss = _number(stats.get("average_packet_loss"))
    comparisons: list[str] = []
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


def resolve_device_name(device: dict[str, object]) -> str:
    """Return the best human-readable name for a device, never 'Unknown'."""
    # Walk identity fields down to "Unnamed device" so raw placeholder strings never surface in the UI.
    for field in ("nickname", "device_name", "hostname", "vendor", "ip_address"):
        candidate = str(device.get(field) or "").strip()
        if candidate.lower() not in _PLACEHOLDER_DEVICE_NAMES:
            return candidate
    return "Unnamed device"


def _build_security_findings(
    devices: list[dict[str, object]],
    *,
    expected_set: set[str],
    is_self_only: bool,
    wan: dict[str, object],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    seen_keys: set[str] = set()

    def append_finding(
        *,
        key: str,
        kind: str,
        severity: str,
        title: str,
        problem: str,
        context: str,
        explanation: str,
        fix_step: str,
        ip_address: str = "",
        mac_address: str = "",
        port: int | None = None,
        alt_keys: Iterable[str] = (),
    ) -> None:
        if key in seen_keys:
            return
        seen_keys.add(key)
        expected = _is_finding_expected(key, expected_set, alt_keys=alt_keys)
        findings.append(
            {
                "key": key,
                "kind": kind,
                "severity": severity,
                "title": title,
                "problem": problem,
                "context": context,
                "explanation": explanation,
                "meaning": explanation,
                "fix_step": fix_step,
                "steps": _split_steps(fix_step),
                "ip_address": ip_address,
                "mac_address": mac_address,
                "port": port,
                "expected": expected,
            }
        )

    if is_self_only:
        append_finding(
            key="scan:self_only",
            kind="self_only",
            severity="High",
            title="Only this PC responded to the scan",
            problem="No router or peer devices responded",
            context="Local network",
            explanation=(
                "Only this computer answered during discovery, so local router and "
                "device reachability could not be verified."
            ),
            fix_step=(
                "Check that Wi-Fi or Ethernet is connected to your router, then "
                "scan again."
            ),
        )

    if wan["internet_reachable"] is False:
        append_finding(
            key="wan:offline",
            kind="wan",
            severity="High",
            title="No internet connection detected",
            problem="No internet connection detected (LAN only)",
            context="Internet / WAN link",
            explanation=(
                "Your local network responded, but external internet checks failed."
            ),
            fix_step=(
                "Check your modem, WAN cable, or internet provider status, then "
                "run Check connection."
            ),
        )
    elif wan["internet_reachable"] is True and wan["dns_resolved"] is False:
        append_finding(
            key="wan:dns",
            kind="wan",
            severity="High",
            title="DNS resolution failed",
            problem="Website names could not be resolved (DNS failed)",
            context="DNS resolver",
            explanation=(
                "The internet probe responded, but website names like google.com "
                "could not be translated to addresses."
            ),
            fix_step=(
                "Check the DNS settings on your router or Windows adapter, or "
                "restart your router."
            ),
        )

    for device in devices:
        address = str(device.get("ip_address") or "this device").strip()
        mac = _canonical_mac_upper(device.get("mac_address"))
        dev_id = _device_finding_id(device)
        identity = resolve_device_name(device)
        raw_loss = _device_metric(device, "packet_loss_pct", "packet_loss")
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        average = _device_metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        maximum = _device_metric(device, "max_latency_ms", "max_latency")
        reachable = _is_reachable(device, raw_loss)
        context = f"{identity} · {address}" if address else identity

        if not reachable:
            fix_step = f"Check that {identity} is powered on and connected to the network."
            append_finding(
                key=f"unreachable:{dev_id}",
                kind="unreachable",
                severity="High",
                title=f"Device not responding: {identity}",
                problem=f"Device not responding: {identity}",
                context=context,
                explanation=f"{address} did not respond to the network check.",
                fix_step=fix_step,
                ip_address=address,
                mac_address=mac,
                alt_keys=[f"unreachable:{address}"] if address else (),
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
                fix_step = (
                    "Restart your router, then scan again to check whether packet "
                    "loss improves."
                )
                explanation = f"{identity} is losing {loss:.1f}% of network checks."
            else:
                fix_step = (
                    f"Check the signal to {identity} and move it closer to the "
                    "router if needed."
                )
                latency = average if average is not None else maximum
                explanation = f"{identity} is responding slowly ({latency:.0f} ms)."
            append_finding(
                key=f"weak:{dev_id}",
                kind="weak",
                severity=severity,
                title=f"Weak connection: {identity}",
                problem=f"Weak connection: {identity}",
                context=context,
                explanation=explanation,
                fix_step=fix_step,
                ip_address=address,
                mac_address=mac,
                alt_keys=[f"weak:{address}"] if address else (),
            )

        if device.get("is_new"):
            fix_step = (
                f"Confirm {identity} belongs on your network, then give it a "
                "recognizable nickname if it is yours."
            )
            append_finding(
                key=f"new:{dev_id}",
                kind="new",
                severity="Medium",
                title=f"Review new device: {identity}",
                problem=f"Review new device: {identity}",
                context=context,
                explanation=f"{address} was not in the known-device baseline.",
                fix_step=fix_step,
                ip_address=address,
                mac_address=mac,
                alt_keys=[f"new:{address}"] if address else (),
            )

        for advisory in analyze_open_ports(_normalize_ports(device.get("open_ports"))):
            port = int(advisory["port"])
            port_key = f"port:{dev_id}:{port}"
            alt_port_keys = [
                k
                for k in (
                    f"port:{address}:{port}" if address else "",
                    f"{address}:{port}" if address else "",
                    f"{mac}:{port}" if mac else "",
                )
                if k
            ]
            append_finding(
                key=port_key,
                kind="port",
                severity=str(advisory["risk"]),
                title=f"{advisory['service']} open on {identity}",
                problem=f"{advisory['service']} open on port {port}",
                context=context,
                explanation=str(advisory["plain_meaning"]),
                fix_step=str(advisory["fix_step"]),
                ip_address=address,
                mac_address=mac,
                port=port,
                alt_keys=alt_port_keys,
            )

    append_finding(
        key="hygiene:router_firewall",
        kind="baseline",
        severity="Info",
        title="Keep the router firewall enabled",
        problem="Keep the router firewall enabled",
        context="Local network",
        explanation="A firewall helps block unwanted connections from outside your home.",
        fix_step="Leave the router firewall enabled and block unsolicited inbound traffic.",
    )
    append_finding(
        key="hygiene:unique_passwords",
        kind="baseline",
        severity="Info",
        title="Use unique device passwords",
        problem="Use unique device passwords",
        context="Local network",
        explanation="Default or reused passwords make devices easier to access.",
        fix_step="Replace default device passwords with long, unique passwords.",
    )

    severity_rank = {"High": 0, "Medium": 1, "Info": 2}
    findings.sort(key=lambda item: severity_rank.get(str(item["severity"]), 3))
    return findings


def build_insights(
    devices: list[dict[str, object]],
    *,
    expected_findings: Iterable[str] | None = None,
    wan_status: dict[str, object] | None = None,
) -> list[str]:
    """Create concise, rule-based observations from canonical scan measurements."""
    device_rows = list(devices)
    if not device_rows:
        return ["Run a network scan to see devices and connection insights."]

    expected_set = _normalize_expected_set(expected_findings)
    wan = _normalize_wan_status(wan_status)
    _, _, summary = _evaluate_radar_and_metrics(device_rows, expected_set)
    insights: list[str] = []

    if summary["reachable_count"] == 0:
        insights.append(
            "No devices responded during the scan. Check your adapter and router connection."
        )
    elif summary["is_self_only"]:
        insights.append(
            "Only this PC responded—no router or peer devices were detected."
        )

    if wan["internet_reachable"] is False:
        insights.append(
            "Your router responded on LAN, but no internet connection was detected."
        )
    elif wan["internet_reachable"] is True and wan["dns_resolved"] is False:
        insights.append(
            "Internet probe responded, but DNS resolution failed."
        )

    average_latency = _number(summary["avg_latency_ms"])
    if average_latency is not None:
        if average_latency >= 100:
            insights.append(
                f"Average response time is elevated at {average_latency:.0f} ms."
            )
        elif average_latency <= 50 and not summary["is_self_only"] and wan["internet_reachable"] is not False:
            insights.append("Devices are responding quickly, averaging under 50 ms.")

    reachable_losses = [
        min(100.0, max(0.0, val))
        for dev in device_rows
        if _is_reachable(dev, val := _device_metric(dev, "packet_loss_pct", "packet_loss"))
        and val is not None
    ]
    if reachable_losses and max(reachable_losses) > 0:
        insights.append(
            f"Packet loss was detected, reaching {max(reachable_losses):.1f}%."
        )

    unreachable = int(summary["unreachable_count"] or 0)
    if unreachable:
        insights.append(f"{unreachable} device(s) did not respond.")

    active_new = 0
    active_risky_ports = 0
    for dev in device_rows:
        dev_id = _device_finding_id(dev)
        ip = str(dev.get("ip_address") or "").strip()
        mac = _canonical_mac_upper(dev.get("mac_address"))
        if dev.get("is_new") and not _is_finding_expected(
            f"new:{dev_id}", expected_set, alt_keys=[f"new:{ip}"] if ip else ()
        ):
            active_new += 1
        for advisory in analyze_open_ports(_normalize_ports(dev.get("open_ports"))):
            if advisory["risk"] != "High":
                continue
            port = int(advisory["port"])
            if not _is_finding_expected(
                f"port:{dev_id}:{port}",
                expected_set,
                alt_keys=[
                    k
                    for k in (
                        f"port:{ip}:{port}" if ip else "",
                        f"{ip}:{port}" if ip else "",
                        f"{mac}:{port}" if mac else "",
                    )
                    if k
                ],
            ):
                active_risky_ports += 1

    if active_new:
        insights.append(f"Review {active_new} new device(s) on your network.")
    if active_risky_ports:
        insights.append(f"{active_risky_ports} high-risk open port(s) need review.")
    if not insights:
        insights.append("No connection or security concerns were identified.")
    return insights[:5]


def evaluate_scan_ground_truth(
    devices: Iterable[dict[str, object]],
    *,
    previous_summary: dict[str, object] | None = None,
    expected_findings: Iterable[str] | None = None,
    wan_status: dict[str, object] | None = None,
) -> dict[str, object]:
    """Single canonical ground-truth evaluation across all UI views and exported reports."""
    device_rows = [dict(row) for row in devices]
    expected_set = _normalize_expected_set(expected_findings)
    wan = _normalize_wan_status(wan_status)

    radar_axes, radar_details, summary = _evaluate_radar_and_metrics(
        device_rows, expected_set
    )
    health = calculate_network_health(
        device_rows,
        radar_axes=radar_axes,
        expected_findings=expected_findings,
        wan_status=wan,
    )
    security_findings = _build_security_findings(
        device_rows,
        expected_set=expected_set,
        is_self_only=bool(summary["is_self_only"]),
        wan=wan,
    )
    active_recommendations = [
        item for item in security_findings if not item.get("expected")
    ]

    top_actions: list[str] = []
    for item in active_recommendations:
        if item["severity"] == "Info":
            continue
        action = str(item["fix_step"])
        if action not in top_actions:
            top_actions.append(action)
        if len(top_actions) == 3:
            break

    trend_summary = _trend_summary(health, device_rows, previous_summary)
    insights = build_insights(
        device_rows,
        expected_findings=expected_findings,
        wan_status=wan,
    )
    action_plan = {
        "health": health,
        "top_actions": top_actions,
        "trend_summary": trend_summary,
        "recommendations": active_recommendations,
        "radar_axes": radar_axes,
        "radar_details": radar_details,
        "summary": summary,
        "wan_status": wan,
        "security_findings": security_findings,
    }
    return {
        "summary": summary,
        "wan_status": wan,
        "radar_axes": radar_axes,
        "radar_details": radar_details,
        "health": health,
        "security_findings": security_findings,
        "priority_actions": top_actions,
        "trend_summary": trend_summary,
        "insights": insights,
        "action_plan": action_plan,
    }


def generate_action_plan(
    devices: list[dict[str, object]],
    previous_summary: dict[str, object] | None = None,
    *,
    expected_findings: Iterable[str] | None = None,
    wan_status: dict[str, object] | None = None,
) -> dict[str, object]:
    """Summarize scan health and prioritize plain-English next steps via canonical evaluation."""
    return evaluate_scan_ground_truth(
        devices,
        previous_summary=previous_summary,
        expected_findings=expected_findings,
        wan_status=wan_status,
    )["action_plan"]
