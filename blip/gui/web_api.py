"""JSON-safe bridge between the BLIP web interface and Python services."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from datetime import datetime, timezone
import ipaddress
import json
import logging
import math
import os
import re
import sqlite3
import subprocess
import threading
import time

from blip.core.analyzer import (
    analyze_open_ports,
    calculate_statistics,
    classify_status,
    flag_new_devices,
    generate_action_plan,
    resolve_device_name,
)
from blip.core.scanner import (
    discover_devices,
    get_local_network_info,
    ping_metrics,
    scan_ports,
)
from blip.core.troubleshooter import get_default_gateway, run_quick_troubleshoot
from blip.database.db_manager import DatabaseManager
from blip.gui.copy import BUTTONS, HELP_ITEMS, HELP_MODAL_INTRO, HELP_MODAL_TITLE, TECHNICAL_HELP
from blip.reporting.report_generator import (
    format_support_summary,
    generate_html_report,
    generate_pdf_report,
)

logger = logging.getLogger(__name__)

_HIGH_RISK_PORTS = {21, 23, 445, 3306, 3389, 5900}
RADAR_AXES: tuple[tuple[str, str], ...] = (
    ("speed", "Speed"),
    ("stability", "Stability"),
    ("packet_loss", "Packet loss"),
    ("device_health", "Device health"),
    ("security", "Security"),
)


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
    return ports


def _risky_port_count(devices: list[dict[str, object]]) -> int:
    count = 0
    for device in devices:
        for port in _normalize_ports(device.get("open_ports")):
            count += port in _HIGH_RISK_PORTS
    return count


def _clamp_score(value: float) -> int:
    return int(round(max(0.0, min(100.0, value))))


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


def _number(value: object) -> float | None:
    try:
        result = float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
    return result if result is not None and math.isfinite(result) else None


def _metric_value(result: object, *keys: str) -> float | None:
    for key in keys:
        value = (
            result.get(key)
            if isinstance(result, Mapping)
            else getattr(result, key, None)
        )
        parsed = _number(value)
        if parsed is not None:
            return parsed
    return None


def _device_values(
    devices: list[dict[str, object]],
    *keys: str,
) -> list[float]:
    values = []
    for device in devices:
        value = next(
            (
                number
                for key in keys
                if (number := _number(device.get(key))) is not None
            ),
            None,
        )
        if value is not None:
            values.append(value)
    return values


def _evaluate_radar(
    devices: list[dict[str, object]],
) -> tuple[dict[str, int], dict[str, dict[str, object]]]:
    if not devices:
        empty_scores = {key: 0 for key, _ in RADAR_AXES}
        empty_summaries = {
            "speed": "Run a scan to measure average response speed.",
            "stability": "Run a scan to measure latency spikes and jitter.",
            "packet_loss": "Run a scan to check for dropped network checks.",
            "device_health": "Run a scan to check how many devices are healthy.",
            "security": "Run a scan to check for new devices and risky open ports.",
        }
        empty_details = {
            key: {"label": label, "score": 0, "summary": empty_summaries[key]}
            for key, label in RADAR_AXES
        }
        return empty_scores, empty_details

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
    new_devices = 0

    for device in devices:
        raw_loss = _metric_value(device, "packet_loss_pct", "packet_loss")
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        avg = _metric_value(device, "avg_latency_ms", "avg_latency", "latency_ms")
        if avg is not None and avg < 0.0:
            avg = 0.0
        maximum = _metric_value(device, "max_latency_ms", "max_latency")
        if maximum is not None and maximum < 0.0:
            maximum = 0.0

        status = str(device.get("status", "")).strip().lower()
        reachable = (
            device.get("host_up") is not False
            and status != "unreachable"
            and loss < 100.0
        )
        losses.append(100.0 if not reachable else loss)

        if not reachable:
            unreachable_count += 1
        elif status == "slow" or loss > 0.0 or (avg is not None and avg >= 100.0):
            slow_count += 1
            health_weight_sum += 0.5
        else:
            healthy_count += 1
            health_weight_sum += 1.0

        if reachable and avg is not None:
            resolved_max = max(avg, maximum) if maximum is not None else avg
            reachable_latencies.append(avg)
            reachable_maximums.append(resolved_max)
            jitter_spreads.append(max(0.0, resolved_max - avg))

        for advisory in analyze_open_ports(_normalize_ports(device.get("open_ports"))):
            if advisory["risk"] == "High":
                high_risk_ports += 1
            elif advisory["risk"] == "Medium":
                medium_risk_ports += 1
        if device.get("is_new"):
            new_devices += 1

    reachable_count = len(devices) - unreachable_count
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
        - new_devices * 15.0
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
    if new_devices:
        security_parts.append(
            f"{new_devices} new {'device' if new_devices == 1 else 'devices'}"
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
        key: {
            "label": label,
            "score": scores[key],
            "summary": summaries[key],
        }
        for key, label in RADAR_AXES
    }
    return scores, details


def compute_radar_axes(devices: list[dict[str, object]]) -> dict[str, int]:
    """Return normalized 0–100 scores for the five UI radar axes."""
    scores, _ = _evaluate_radar(devices)
    return scores


def compute_radar_details(
    devices: list[dict[str, object]],
) -> dict[str, dict[str, object]]:
    """Return axis labels, clamped 0–100 scores, and factual summaries."""
    _, details = _evaluate_radar(devices)
    return details


def build_insights(devices: list[dict[str, object]]) -> list[str]:
    """Create concise, rule-based observations from scan measurements."""
    if not devices:
        return ["Run a network scan to see devices and connection insights."]

    insights: list[str] = []
    latency_values = _device_values(
        devices, "avg_latency_ms", "avg_latency", "latency_ms"
    )
    loss_values = _device_values(devices, "packet_loss_pct", "packet_loss")
    if latency_values:
        average_latency = sum(latency_values) / len(latency_values)
        if average_latency >= 100:
            insights.append(
                f"Average response time is elevated at {average_latency:.0f} ms."
            )
        elif average_latency <= 50:
            insights.append("Devices are responding quickly, averaging under 50 ms.")
    if loss_values and max(loss_values) > 0:
        insights.append(
            f"Packet loss was detected, reaching {max(loss_values):.1f}%."
        )
    unreachable = sum(
        str(device.get("status", "")).lower() == "unreachable"
        or (_number(device.get("packet_loss_pct", device.get("packet_loss"))) or 0) >= 100
        for device in devices
    )
    if unreachable:
        insights.append(f"{unreachable} device(s) did not respond.")
    new_devices = sum(bool(device.get("is_new")) for device in devices)
    if new_devices:
        insights.append(f"Review {new_devices} new device(s) on your network.")
    risky_ports = _risky_port_count(devices)
    if risky_ports:
        insights.append(f"{risky_ports} high-risk open port(s) need review.")
    if not insights:
        insights.append("No connection or security concerns were identified.")
    return insights[:5]


def infer_device_type(device: dict[str, object]) -> str:
    """Infer a display category from a device's available identity fields."""
    identity = " ".join(
        str(device.get(key, ""))
        for key in ("device_role", "hostname", "vendor", "nickname")
    ).casefold()
    identity = re.sub(r"[^a-z0-9]+", " ", identity)
    categories = (
        ("router", ("router", "gateway", "access point", "wi fi")),
        ("phone", ("phone", "iphone", "android", "mobile")),
        ("tv", ("television", "smart tv", "tv", "roku", "chromecast", "fire tv")),
        ("laptop", ("laptop", "notebook", "computer", "desktop", "windows pc", "macbook")),
        ("iot", ("camera", "printer", "thermostat", "smart", "sensor", "speaker", "plug")),
    )
    for device_type, keywords in categories:
        if any(f" {keyword} " in f" {identity} " for keyword in keywords):
            return device_type
    return "unknown"


class _ApiController:
    """Keep Python services and worker state outside the pywebview API object."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self.database = database or DatabaseManager()
        self._lock = threading.Lock()
        self._scan_cancel: threading.Event | None = None
        self._scan_thread: threading.Thread | None = None
        self._troubleshoot_thread: threading.Thread | None = None
        self._live_watch_stop: threading.Event | None = None
        self._live_watch_thread: threading.Thread | None = None
        self._network_info: dict[str, object] = {}
        self._last_troubleshoot: dict[str, object] = {}
        self._latest_scan: dict[str, object] | None = None
        self._closed = False

    def _emit(self, event_name: str, payload: dict[str, object]) -> None:
        script = (
            "window.dispatchEvent(new CustomEvent("
            f"{json.dumps(event_name)}, "
            f"{{ detail: {json.dumps(payload)} }}));"
        )
        from blip.gui.web_window import emit_js

        emit_js(script)

    @staticmethod
    def _json_devices(
        devices: list[dict[str, object]],
        nicknames: dict[str, str],
    ) -> list[dict[str, object]]:
        result = []
        for original in devices:
            device = dict(original)
            mac = DatabaseManager.normalize_mac(device.get("mac_address"))
            if mac:
                device["mac_address"] = mac
                device["nickname"] = nicknames.get(mac, "")
            else:
                device["nickname"] = ""
            device["device_type"] = infer_device_type(device)
            device["display_name"] = resolve_device_name(device)
            result.append(device)
        return result

    @staticmethod
    def _count_risky_devices(devices: list[dict[str, object]]) -> int:
        risky = 0
        for device in devices:
            status = str(device.get("status") or "").strip().lower()
            ports = _normalize_ports(device.get("open_ports"))
            advisories = analyze_open_ports(ports)
            has_risky_port = any(
                item.get("risk") in {"High", "Medium"} for item in advisories
            )
            if status in {"slow", "unreachable"} or has_risky_port:
                risky += 1
        return risky

    @staticmethod
    def _build_scan_comparison(
        current_scan: dict[str, object] | None,
        devices: list[dict[str, object]],
        action_plan: dict[str, object],
        previous: dict[str, object] | None,
    ) -> dict[str, object]:
        if current_scan is None:
            return {
                "has_previous": False,
                "previous_score": None,
                "score_delta": None,
                "new_devices_count": 0,
                "previous_device_count": None,
                "current_device_count": 0,
                "device_delta": None,
                "previous_latency_ms": None,
                "current_latency_ms": None,
                "latency_delta_ms": None,
                "previous_max_latency_ms": None,
                "current_max_latency_ms": None,
                "max_latency_delta_ms": None,
                "previous_loss_pct": None,
                "current_loss_pct": None,
                "loss_delta_pct": None,
                "summary_text": "No scan recorded yet.",
            }
        stats = calculate_statistics(devices)
        current_score = (
            action_plan.get("health", {}).get("score")
            if isinstance(action_plan.get("health"), dict)
            else current_scan.get("health_score")
        )
        current_latency = current_scan.get("avg_latency")
        if current_latency is None:
            current_latency = stats.get("average_latency_ms")
        max_candidates = _device_values(devices, "max_latency_ms", "max_latency", "avg_latency_ms", "avg_latency", "latency_ms")
        current_max_latency = max(max_candidates) if max_candidates else None
        current_loss = current_scan.get("packet_loss")
        if current_loss is None:
            current_loss = stats.get("average_packet_loss")
        current_device_count = len(devices)
        new_devices_count = sum(1 for item in devices if item.get("is_new"))
        if previous is None:
            return {
                "has_previous": False,
                "previous_score": None,
                "score_delta": None,
                "new_devices_count": new_devices_count,
                "previous_device_count": None,
                "current_device_count": current_device_count,
                "device_delta": None,
                "previous_latency_ms": None,
                "current_latency_ms": (
                    int(round(float(current_latency)))
                    if current_latency is not None
                    else None
                ),
                "latency_delta_ms": None,
                "previous_max_latency_ms": None,
                "current_max_latency_ms": (
                    int(round(float(current_max_latency)))
                    if current_max_latency is not None
                    else None
                ),
                "max_latency_delta_ms": None,
                "previous_loss_pct": None,
                "current_loss_pct": (
                    round(float(current_loss), 1)
                    if current_loss is not None
                    else None
                ),
                "loss_delta_pct": None,
                "summary_text": (
                    f"First recorded scan · {new_devices_count} new "
                    f"{'device' if new_devices_count == 1 else 'devices'}"
                    if new_devices_count
                    else "First recorded baseline scan."
                ),
            }
        prev_score = previous.get("health_score")
        score_delta: int | None = None
        if current_score is not None and prev_score is not None:
            score_delta = int(round(float(current_score))) - int(round(float(prev_score)))
        prev_latency = previous.get("avg_latency")
        latency_delta: int | None = None
        if current_latency is not None and prev_latency is not None:
            latency_delta = int(round(float(current_latency))) - int(round(float(prev_latency)))
        prev_max_latency = previous.get("max_latency")
        max_latency_delta: int | None = None
        if current_max_latency is not None and prev_max_latency is not None:
            max_latency_delta = int(round(float(current_max_latency))) - int(round(float(prev_max_latency)))
        prev_loss = previous.get("packet_loss")
        loss_delta: float | None = None
        if current_loss is not None and prev_loss is not None:
            loss_delta = round(float(current_loss) - float(prev_loss), 1)
        prev_device_count = previous.get("device_count")
        device_delta: int | None = None
        if prev_device_count is not None:
            device_delta = current_device_count - int(prev_device_count)
        parts: list[str] = []
        if score_delta is not None:
            sign = "+" if score_delta > 0 else ""
            parts.append(f"Score {sign}{score_delta}")
        parts.append(
            f"{new_devices_count} new {'device' if new_devices_count == 1 else 'devices'}"
        )
        if latency_delta is not None:
            sign = "+" if latency_delta > 0 else ""
            parts.append(f"{sign}{latency_delta} ms avg latency")
        return {
            "has_previous": True,
            "previous_score": int(round(float(prev_score))) if prev_score is not None else None,
            "score_delta": score_delta,
            "new_devices_count": new_devices_count,
            "previous_device_count": int(prev_device_count) if prev_device_count is not None else None,
            "current_device_count": current_device_count,
            "device_delta": device_delta,
            "previous_latency_ms": (
                int(round(float(prev_latency))) if prev_latency is not None else None
            ),
            "current_latency_ms": (
                int(round(float(current_latency))) if current_latency is not None else None
            ),
            "latency_delta_ms": latency_delta,
            "previous_max_latency_ms": (
                int(round(float(prev_max_latency))) if prev_max_latency is not None else None
            ),
            "current_max_latency_ms": (
                int(round(float(current_max_latency))) if current_max_latency is not None else None
            ),
            "max_latency_delta_ms": max_latency_delta,
            "previous_loss_pct": (
                round(float(prev_loss), 1) if prev_loss is not None else None
            ),
            "current_loss_pct": (
                round(float(current_loss), 1) if current_loss is not None else None
            ),
            "loss_delta_pct": loss_delta,
            "summary_text": " · ".join(parts),
        }

    def _scan_payload(
        self,
        scan: dict[str, object] | None,
        history: list[dict[str, object]] | None = None,
    ) -> dict[str, object]:
        nicknames = self.database.get_nicknames()
        current_scan = dict(scan) if scan is not None else None
        devices: list[dict[str, object]] = []
        if current_scan is not None:
            raw_devices = current_scan.get("devices")
            devices = self._json_devices(
                raw_devices if isinstance(raw_devices, list) else [],
                nicknames,
            )
            current_scan["devices"] = devices
        previous = None
        if current_scan is not None:
            previous = self.database.get_previous_scan_summary(
                exclude_scan_id=(
                    str(current_scan["scan_id"])
                    if current_scan.get("scan_id") is not None
                    else None
                )
            )
        action_plan = generate_action_plan(devices, previous) if current_scan else {}
        trend_points = []
        for item in reversed(list(history or [])):
            item_devices = item.get("devices")
            device_list = item_devices if isinstance(item_devices, list) else []
            score = item.get("health_score")
            if score is None:
                score = generate_action_plan(device_list)["health"]["score"]
            avg_lat = _number(item.get("avg_latency"))
            if avg_lat is None:
                lat_values = _device_values(
                    device_list, "avg_latency_ms", "avg_latency", "latency_ms"
                )
                avg_lat = (
                    round(sum(lat_values) / len(lat_values), 2)
                    if lat_values
                    else None
                )
            else:
                avg_lat = round(avg_lat, 2)
            trend_points.append(
                {
                    "scan_id": item.get("scan_id"),
                    "timestamp": item.get("timestamp") or item.get("started_at"),
                    "score": score,
                    "avg_latency": avg_lat,
                }
            )
        radar_axes, radar_details = _evaluate_radar(devices)
        network_info = self._current_network_info(current_scan)
        self._latest_scan = current_scan
        scan_comparison = self._build_scan_comparison(
            current_scan, devices, action_plan, previous
        )
        return {
            "latest_scan": current_scan,
            "history": history or [],
            "trend_points": trend_points,
            "nicknames": nicknames,
            "expected_findings": self.database.get_expected_findings(),
            "action_plan": action_plan,
            "scan_comparison": scan_comparison,
            "radar_axes": radar_axes,
            "radar_details": radar_details,
            "network_info": network_info,
            "gateway_ip": str(network_info.get("gateway_ip") or ""),
            "network_cidr": str(network_info.get("network_cidr") or network_info.get("subnet") or ""),
            "insights": build_insights(devices),
        }

    def _current_network_info(
        self, scan: dict[str, object] | None = None
    ) -> dict[str, str]:
        if self._network_info:
            info = {
                "ip_address": str(self._network_info.get("ip_address") or ""),
                "subnet": str(self._network_info.get("subnet") or ""),
                "gateway_ip": str(self._network_info.get("gateway_ip") or ""),
            }
        else:
            try:
                detected = get_local_network_info()
                info = {
                    "ip_address": detected.ip_address,
                    "subnet": detected.subnet,
                    "interface": detected.interface,
                    "gateway_ip": "",
                }
                self._network_info = dict(info)
            except (OSError, RuntimeError, ValueError):
                info = {"ip_address": "", "subnet": "", "gateway_ip": ""}
        if scan:
            scan_subnet = str(scan.get("subnet") or scan.get("network") or "")
            if scan_subnet and not info.get("subnet"):
                info["subnet"] = scan_subnet
            if not info.get("gateway_ip") and isinstance(scan.get("devices"), list):
                for dev in scan["devices"]:
                    if (
                        isinstance(dev, dict)
                        and str(dev.get("device_role") or "").strip().lower() == "main router"
                        and dev.get("ip_address")
                    ):
                        info["gateway_ip"] = str(dev["ip_address"])
                        break
        if not info.get("gateway_ip"):
            try:
                gateway = get_default_gateway()
                if gateway:
                    info["gateway_ip"] = str(gateway)
                    if self._network_info:
                        self._network_info["gateway_ip"] = str(gateway)
            except (OSError, RuntimeError, ValueError):
                pass
        info["network_cidr"] = info.get("subnet", "")
        return info

    def get_initial_state(self) -> dict[str, object]:
        """Return persisted scan data and shared UI copy for initial rendering."""
        history = self.database.scan_history(limit=20)
        latest = history[0] if history else None
        state = self._scan_payload(latest, history)
        copy = {
            "buttons": dict(BUTTONS),
            "help_modal_title": HELP_MODAL_TITLE,
            "help_modal_intro": HELP_MODAL_INTRO,
            "help_items": [list(item) for item in HELP_ITEMS],
            "technical_help": {
                key: dict(value) for key, value in TECHNICAL_HELP.items()
            },
        }
        glossary = [
            {"term": item["label"], "definition": item["tooltip"]}
            for item in TECHNICAL_HELP.values()
        ]
        state.update({"copy": copy, "glossary": glossary})
        return state

    def start_scan(self) -> dict[str, object]:
        """Start a cancelable LAN discovery worker."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._scan_thread is not None and self._scan_thread.is_alive():
                return {"status": "already_running"}
            cancel_event = threading.Event()
            self._scan_cancel = cancel_event
            worker = threading.Thread(
                target=self._scan_worker,
                args=(cancel_event,),
                name="blip-network-scan",
                daemon=True,
            )
            self._scan_thread = worker
            worker.start()
        return {"status": "started"}

    def cancel_scan(self) -> dict[str, object]:
        """Request cancellation of the active discovery worker."""
        with self._lock:
            cancel_event = self._scan_cancel
        if cancel_event is None or cancel_event.is_set():
            return {"status": "not_running"}
        cancel_event.set()
        self._emit("blip:scan-cancelling", {"status": "cancelling"})
        return {"status": "cancelling"}

    def _scan_worker(self, cancel_event: threading.Event) -> None:
        started = time.perf_counter()
        try:
            network = get_local_network_info()
            gateway = str(
                self._network_info.get("gateway_ip")
                or getattr(network, "gateway_ip", "")
                or ""
            )
            self._network_info = {
                "ip_address": network.ip_address,
                "subnet": network.subnet,
                "gateway_ip": gateway,
            }
            self._emit(
                "blip:scan-started",
                {
                    "subnet": network.subnet,
                    "network_cidr": network.subnet,
                    "ip_address": network.ip_address,
                    "gateway_ip": gateway,
                },
            )

            def progress(completed: int, total: int, active: int) -> None:
                self._emit(
                    "blip:scan-progress",
                    {"completed": completed, "total": total, "active": active},
                )

            devices = discover_devices(
                network.subnet,
                progress_cb=progress,
                cancel_event=cancel_event,
            )
            with self._lock:
                if self._closed:
                    return
            previous = self.database.get_previous_scan_summary()
            known_macs = self.database.get_known_macs()
            nicknames = self.database.get_nicknames()
            flag_new_devices(devices, known_macs)
            for device in devices:
                mac = DatabaseManager.normalize_mac(device.get("mac_address"))
                if mac:
                    device["mac_address"] = mac
                    device["nickname"] = nicknames.get(mac, "")
                else:
                    device["nickname"] = ""
                device["status"] = classify_status(
                    _number(device.get("avg_latency_ms")),
                    _number(device.get("packet_loss_pct")) or 0,
                )
                device["device_type"] = infer_device_type(device)

            action_plan = generate_action_plan(devices, previous)
            stats = calculate_statistics(devices)
            lat_values = _device_values(
                devices, "avg_latency_ms", "avg_latency", "latency_ms"
            )
            avg_latency = (
                round(sum(lat_values) / len(lat_values), 2)
                if lat_values
                else stats["average_latency_ms"]
            )
            timestamp = datetime.now(timezone.utc).isoformat()
            scan_id = self.database.save_scan(
                network.subnet,
                devices,
                duration_sec=time.perf_counter() - started,
                health_score=int(action_plan["health"]["score"]),
                avg_latency=avg_latency,
                packet_loss=stats["average_packet_loss"],
            )
            self.database.upsert_device_profiles(devices, timestamp)
            history = self.database.scan_history(limit=20)
            scan = history[0] if history else self.database.latest_scan()
            payload = self._scan_payload(scan, history)
            payload["cancelled"] = cancel_event.is_set()
            payload["scan_id"] = scan_id
            self._emit("blip:scan-complete", payload)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Network scan failed.")
            self._emit("blip:scan-error", {"message": str(exc)})
        finally:
            with self._lock:
                if self._scan_cancel is cancel_event:
                    self._scan_cancel = None

    def run_troubleshoot(self) -> dict[str, object]:
        """Run the fixed-endpoint connection diagnostic in a daemon worker."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if (
                self._troubleshoot_thread is not None
                and self._troubleshoot_thread.is_alive()
            ):
                return {"status": "already_running"}
            worker = threading.Thread(
                target=self._troubleshoot_worker,
                name="blip-troubleshoot",
                daemon=True,
            )
            self._troubleshoot_thread = worker
            worker.start()
        return {"status": "started"}

    def _troubleshoot_worker(self) -> None:
        try:
            result = run_quick_troubleshoot()
            self._last_troubleshoot = result
            self._emit("blip:troubleshoot-complete", result)
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Connection troubleshooting failed.")
            self._emit("blip:troubleshoot-error", {"message": str(exc)})

    def rename_device(self, mac: str, nickname: str) -> dict[str, object]:
        """Persist a device nickname and return synced nicknames and latest scan state."""
        normalized_mac = DatabaseManager.normalize_mac(mac)
        if not normalized_mac:
            return {
                "status": "error",
                "message": "This device has no valid MAC address, so it cannot be renamed.",
            }
        if not isinstance(nickname, str):
            return {"status": "error", "message": "Nickname must be text."}
        cleaned = nickname.strip()
        try:
            self.database.set_device_nickname(normalized_mac, cleaned)
            history = self.database.scan_history(limit=20)
            latest = history[0] if history else None
            state = self._scan_payload(latest, history)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Device nickname could not be saved.")
            return {"status": "error", "message": str(exc)}
        latest_scan = state["latest_scan"]
        latest_devices = (
            latest_scan.get("devices", []) if isinstance(latest_scan, dict) else []
        )
        return {
            "status": "saved",
            "mac_address": normalized_mac,
            "nickname": cleaned,
            "nicknames": state["nicknames"],
            "latest_scan": latest_scan,
            "devices": latest_devices,
            "action_plan": state["action_plan"],
            "insights": state["insights"],
        }

    def get_device_history(self, identifier: str, limit: int = 12) -> dict[str, object]:
        """Return recent scan latency entries for one device matched by MAC or IP."""
        with self._lock:
            if self._closed:
                return {"status": "closed", "entries": []}
        if not isinstance(identifier, str) or not identifier.strip():
            return {"status": "ok", "entries": []}
        needle = identifier.strip()
        normalized_mac = DatabaseManager.normalize_mac(needle)
        max_entries = max(1, min(int(limit or 12), 20))
        entries: list[dict[str, object]] = []
        try:
            scans = self.database.scan_history(limit=20)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not read device history for %s.", needle)
            return {"status": "error", "message": str(exc), "entries": []}
        for scan in scans:
            scan_devices = scan.get("devices")
            if not isinstance(scan_devices, list):
                continue
            matched = None
            for dev in scan_devices:
                if not isinstance(dev, dict):
                    continue
                dev_mac = DatabaseManager.normalize_mac(dev.get("mac_address"))
                dev_ip = str(dev.get("ip_address") or "").strip()
                if normalized_mac and dev_mac == normalized_mac:
                    matched = dev
                    break
                if not normalized_mac and dev_ip == needle:
                    matched = dev
                    break
            if matched is None:
                continue
            entries.append(
                {
                    "scan_id": scan.get("scan_id"),
                    "timestamp": scan.get("timestamp") or scan.get("started_at") or "",
                    "avg_latency_ms": _metric_value(matched, "avg_latency_ms", "avg_latency", "latency_ms"),
                    "max_latency_ms": _metric_value(matched, "max_latency_ms", "max_latency"),
                    "packet_loss_pct": _metric_value(matched, "packet_loss_pct", "packet_loss"),
                    "status": str(matched.get("status") or ""),
                }
            )
            if len(entries) >= max_entries:
                break
        return {"status": "ok", "entries": entries}

    @staticmethod
    def _private_target(target: str) -> str:
        # Enforce the private IPv4 safety boundary on Live Watch, ping, and port scans at the bridge.
        if not isinstance(target, str):
            raise ValueError("Choose a valid private IPv4 address.")
        target = target.strip()
        match = re.search(r"((?:\d{1,3}\.){3}\d{1,3})\s*$", target)
        candidate = match.group(1) if match else target
        try:
            address = ipaddress.ip_address(candidate)
        except (TypeError, ValueError) as exc:
            raise ValueError("Choose a valid private IPv4 address.") from exc
        if (
            not isinstance(address, ipaddress.IPv4Address)
            or not address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_unspecified
            or address.is_multicast
        ):
            raise ValueError("Live Watch is restricted to private IPv4 addresses.")
        return str(address)

    def start_live_watch(
        self, target: str, interval_sec: float = 1.0
    ) -> dict[str, object]:
        """Start a rolling ping monitor (1s or 2s interval) for a private LAN target."""
        try:
            address = self._private_target(target)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        parsed_interval = _number(interval_sec)
        resolved_interval = (
            2.0 if parsed_interval is not None and parsed_interval >= 1.5 else 1.0
        )
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._live_watch_thread is not None and self._live_watch_thread.is_alive():
                return {"status": "already_running"}
            stop_event = threading.Event()
            self._live_watch_stop = stop_event
            worker = threading.Thread(
                target=self._live_watch_worker,
                args=(address, stop_event, resolved_interval),
                name="blip-live-watch",
                daemon=True,
            )
            self._live_watch_thread = worker
            worker.start()
        return {"status": "started", "target": address}

    def _live_watch_worker(
        self,
        address: str,
        stop_event: threading.Event,
        interval_sec: float = 1.0,
    ) -> None:
        samples: deque[float | None] = deque(maxlen=90)
        maximums: deque[float | None] = deque(maxlen=90)
        timestamps: deque[str] = deque(maxlen=90)
        while not stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                result = ping_metrics(address, count=1)
            except (OSError, ValueError, RuntimeError) as exc:
                logger.exception("Live Watch failed for %s.", address)
                self._emit("blip:live-watch-error", {"target": address, "message": str(exc)})
                return
            raw_latency = _metric_value(result, "avg_latency_ms", "avg_latency")
            raw_maximum = _metric_value(result, "max_latency_ms", "max_latency")
            packet_loss = _metric_value(result, "packet_loss_pct", "packet_loss")
            reachable = raw_latency is not None and (
                packet_loss is None or packet_loss < 100
            )
            samples.append(raw_latency if reachable else None)
            maximums.append(
                (raw_maximum if raw_maximum is not None else raw_latency)
                if reachable
                else None
            )
            timestamps.append(datetime.now(timezone.utc).isoformat())
            valid = [sample for sample in samples if sample is not None]
            valid_maximums = [sample for sample in maximums if sample is not None]
            avg_ms = round(sum(valid) / len(valid), 2) if valid else None
            max_ms = round(max(valid_maximums), 2) if valid_maximums else None
            min_ms = round(min(valid), 2) if valid else None
            loss_pct = round(
                sum(sample is None for sample in samples) / len(samples) * 100,
                2,
            )
            self._emit(
                "blip:live-watch-tick",
                {
                    "target": address,
                    "interval_sec": interval_sec,
                    "sample": samples[-1],
                    "samples": list(samples),
                    "timestamps": list(timestamps),
                    "average_latency_ms": avg_ms,
                    "avg_ms": avg_ms,
                    "max_latency_ms": max_ms,
                    "max_ms": max_ms,
                    "min_latency_ms": min_ms,
                    "min_ms": min_ms,
                    "packet_loss_pct": loss_pct,
                    "loss_pct": loss_pct,
                },
            )
            stop_event.wait(max(0.0, interval_sec - (time.monotonic() - cycle_started)))

    def ping_single_device(self, ip: str) -> dict[str, object]:
        """Run a one-off multi-ping check against a private IPv4 address."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        try:
            address = self._private_target(ip)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        try:
            result = ping_metrics(address, count=4)
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Single-device ping failed for %s.", address)
            return {"status": "error", "message": str(exc)}
        avg_ms = _metric_value(result, "avg_latency_ms", "avg_latency")
        max_ms = _metric_value(result, "max_latency_ms", "max_latency")
        loss_pct = _metric_value(result, "packet_loss_pct", "packet_loss")
        resolved_loss = 100.0 if loss_pct is None and avg_ms is None else (loss_pct or 0.0)
        host_status = classify_status(avg_ms, resolved_loss)
        return {
            "status": "ok",
            "ip_address": address,
            "avg_latency_ms": avg_ms,
            "max_latency_ms": max_ms,
            "packet_loss_pct": resolved_loss,
            "host_status": host_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def stop_live_watch(self) -> dict[str, object]:
        """Stop the active Live Watch loop."""
        with self._lock:
            stop_event = self._live_watch_stop
            worker = self._live_watch_thread
        if stop_event is None or worker is None or not worker.is_alive():
            return {"status": "not_running"}
        stop_event.set()
        if worker is not threading.current_thread():
            worker.join(timeout=3.0)
        if worker.is_alive():
            logger.warning("Live Watch worker did not stop within the timeout.")
            return {"status": "error", "message": "Live Watch is still stopping."}
        return {"status": "stopped"}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        """Scan common ports on a private IPv4 device in a daemon worker."""
        try:
            target = self._private_target(ip)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        worker = threading.Thread(
            target=self._port_scan_worker,
            args=(target,),
            name="blip-port-scan",
            daemon=True,
        )
        worker.start()
        return {"status": "started", "target": target}

    def _port_scan_worker(self, target: str) -> None:
        try:
            ports = scan_ports(target)
            self._emit(
                "blip:port-scan-complete",
                {"ip_address": target, "open_ports": ports},
            )
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Port scan failed for %s.", target)
            self._emit(
                "blip:port-scan-error",
                {"ip_address": target, "message": str(exc)},
            )

    def mark_finding_expected(
        self, finding_key: str, expected: bool = True
    ) -> dict[str, object]:
        """Persist whether a security finding has been marked as expected."""
        try:
            updated = self.database.set_finding_expected(
                finding_key, expected=bool(expected)
            )
            return {
                "status": "ok",
                "finding_key": str(finding_key).strip(),
                "expected": bool(expected),
                "expected_findings": updated,
            }
        except (ValueError, sqlite3.Error) as exc:
            logger.exception("Could not update expected finding %s.", finding_key)
            return {"status": "error", "message": str(exc)}

    def recheck_device_port(self, ip: str, port: int) -> dict[str, object]:
        """Synchronously re-probe one specific port on a private IPv4 target."""
        try:
            target = self._private_target(ip)
            port_num = int(port)
            if not 1 <= port_num <= 65535:
                raise ValueError("Port number must be between 1 and 65535.")
            open_ports = scan_ports(target, ports=[port_num])
            is_open = port_num in open_ports
            with self._lock:
                if self._latest_scan and isinstance(
                    self._latest_scan.get("devices"), list
                ):
                    for dev in self._latest_scan["devices"]:
                        if isinstance(dev, dict) and dev.get("ip_address") == target:
                            current_ports = _normalize_ports(dev.get("open_ports"))
                            if is_open and port_num not in current_ports:
                                current_ports.append(port_num)
                            elif not is_open and port_num in current_ports:
                                current_ports = [p for p in current_ports if p != port_num]
                            dev["open_ports"] = sorted(current_ports)
            return {
                "status": "ok",
                "ip_address": target,
                "port": port_num,
                "is_open": is_open,
            }
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            logger.exception("Single port re-check failed for %s:%s.", ip, port)
            return {"status": "error", "message": str(exc)}

    def _report_snapshot(
        self,
        scan_id: str | int | None = None,
    ) -> tuple[
        list[dict[str, object]],
        dict[str, object],
        dict[str, object],
        dict[str, object],
        dict[str, object] | None,
    ]:
        requested_id = str(scan_id).strip() if scan_id is not None else ""
        target_scan = (
            self.database.get_scan_by_id(requested_id)
            if requested_id
            else self.database.latest_scan()
        )
        if requested_id and target_scan is None:
            raise ValueError(f"Scan '{requested_id}' was not found.")
        nicknames = self.database.get_nicknames()
        devices = self._json_devices(
            target_scan.get("devices", []) if target_scan else [],
            nicknames,
        )
        metadata = dict(target_scan or {})
        metadata.pop("devices", None)
        network_info: dict[str, object] = dict(self._current_network_info(target_scan))
        if target_scan and target_scan.get("subnet"):
            network_info.setdefault("subnet", target_scan["subnet"])
        previous = (
            self.database.get_previous_scan_for(metadata) if metadata else None
        )
        return devices, metadata, network_info, self._last_troubleshoot or {}, previous

    def get_scan_report(
        self, scan_id: str | int | None = None
    ) -> dict[str, object]:
        """Return report data and delta comparison for a selected or latest scan."""
        try:
            devices, metadata, network_info, _, previous = self._report_snapshot(
                scan_id=scan_id
            )
            if not metadata:
                return {"status": "empty", "scan": None}
            action_plan = generate_action_plan(devices, previous)
            stats = dict(calculate_statistics(devices))
            stats["risk_count"] = self._count_risky_devices(devices)
            stats["device_count"] = len(devices)
            comparison = self._build_scan_comparison(
                metadata, devices, action_plan, previous
            )
            return {
                "status": "ok",
                "scan": {**metadata, "devices": devices},
                "stats": stats,
                "action_plan": action_plan,
                "comparison": comparison,
                "network_info": network_info,
            }
        except (ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Could not load report for scan %s.", scan_id)
            return {"status": "error", "message": str(exc)}

    def _export_report(
        self, extension: str, scan_id: str | int | None = None
    ) -> dict[str, object]:
        try:
            from blip.gui.web_window import save_file_dialog

            dialog_result = save_file_dialog(extension)
            if dialog_result["status"] != "selected":
                return dialog_result
            destination = str(dialog_result["path"])
            devices, metadata, network_info, troubleshoot, previous = self._report_snapshot(
                scan_id=scan_id
            )
            action_plan = generate_action_plan(devices, previous)
            stats = calculate_statistics(devices)
            generator = generate_pdf_report if extension == "pdf" else generate_html_report
            output = generator(
                devices,
                destination,
                network_info=network_info,
                ping_results=stats,
                scan_metadata=metadata,
                action_plan=action_plan,
                troubleshoot_result=troubleshoot,
            )
            return {"status": "saved", "path": str(output)}
        except (ImportError, OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not export the %s report.", extension.upper())
            return {"status": "error", "path": None, "message": str(exc)}

    def export_html(self, scan_id: str | int | None = None) -> dict[str, object]:
        """Open a save dialog and generate an HTML report."""
        return self._export_report("html", scan_id=scan_id)

    def export_pdf(self, scan_id: str | int | None = None) -> dict[str, object]:
        """Open a save dialog and generate a PDF report."""
        return self._export_report("pdf", scan_id=scan_id)

    @staticmethod
    def _copy_to_clipboard(text: str) -> None:
        if os.name == "nt":
            try:
                subprocess.run(
                    ["clip"],
                    input=text,
                    text=True,
                    check=True,
                    timeout=5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return
            except (OSError, subprocess.SubprocessError):
                logger.warning("Windows clip utility was unavailable; using Tkinter fallback.")
        import tkinter

        root = None
        try:
            root = tkinter.Tk()
            root.withdraw()
            root.clipboard_clear()
            root.clipboard_append(text)
            root.update()
        except tkinter.TclError as exc:
            raise RuntimeError("The system clipboard is unavailable.") from exc
        finally:
            if root is not None:
                try:
                    root.destroy()
                except tkinter.TclError:
                    logger.debug("Tkinter clipboard window was already closed.")

    def copy_support_summary(
        self, scan_id: str | int | None = None
    ) -> dict[str, object]:
        """Copy the generated support summary and return it for the web UI."""
        try:
            devices, metadata, network_info, troubleshoot, previous = self._report_snapshot(
                scan_id=scan_id
            )
            action_plan = generate_action_plan(devices, previous)
            scan_data = {
                **metadata,
                "devices": devices,
                "network_info": network_info,
            }
            summary = format_support_summary(
                scan_data,
                action_plan,
                troubleshoot_result=troubleshoot,
            )
            self._copy_to_clipboard(summary)
            return {"status": "copied", "text": summary}
        except (ImportError, OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not copy the support summary.")
            return {"status": "error", "text": "", "message": str(exc)}

    def clear_results(self) -> dict[str, object]:
        """Clear saved scans, device profiles, and expected findings."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._scan_cancel is not None:
                self._scan_cancel.set()
            if self._live_watch_stop is not None:
                self._live_watch_stop.set()
            self._latest_scan = None
            self._last_troubleshoot = {}
            self._network_info = {}
        try:
            self.database.clear_all_data()
            return {"status": "cleared", "state": self.get_initial_state()}
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not clear saved results.")
            return {"status": "error", "message": str(exc)}

    def shutdown(self) -> None:
        """Signal active background workers to stop as the window closes."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._scan_cancel is not None:
                self._scan_cancel.set()
            if self._live_watch_stop is not None:
                self._live_watch_stop.set()
            scan_thread = self._scan_thread
            live_thread = self._live_watch_thread
        current_thread = threading.current_thread()
        for worker in (scan_thread, live_thread):
            if worker is not None and worker is not current_thread:
                worker.join(timeout=1.0)


_CONTROLLER_LOCK = threading.Lock()
# Keep locks, SQLite handles, and threads out of BlipWebApi so pywebview never serializes internal state.
_CONTROLLERS: dict[int, _ApiController] = {}


def _controller_for(api: BlipWebApi) -> _ApiController | None:
    with _CONTROLLER_LOCK:
        return _CONTROLLERS.get(api._controller_id)


class BlipWebApi:
    """Expose only JSON-safe handles and methods to pywebview."""

    __slots__ = ("_controller_id",)

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self._controller_id = id(self)
        with _CONTROLLER_LOCK:
            _CONTROLLERS[self._controller_id] = _ApiController(database)

    def get_initial_state(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.get_initial_state() if controller else {"status": "closed"}

    def start_scan(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.start_scan() if controller else {"status": "closed"}

    def cancel_scan(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.cancel_scan() if controller else {"status": "closed"}

    def run_troubleshoot(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.run_troubleshoot() if controller else {"status": "closed"}

    def rename_device(self, mac: str, nickname: str) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.rename_device(mac, nickname)
            if controller
            else {"status": "closed"}
        )

    def get_device_history(self, identifier: str, limit: int = 12) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.get_device_history(identifier, limit=limit)
            if controller
            else {"status": "closed", "entries": []}
        )

    def start_live_watch(
        self, target: str, interval_sec: float = 1.0
    ) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.start_live_watch(target, interval_sec=interval_sec)
            if controller
            else {"status": "closed"}
        )

    def stop_live_watch(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.stop_live_watch() if controller else {"status": "closed"}

    def ping_single_device(self, ip: str) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.ping_single_device(ip) if controller else {"status": "closed"}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.scan_device_ports(ip) if controller else {"status": "closed"}

    def get_scan_report(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.get_scan_report(scan_id=scan_id)
            if controller
            else {"status": "closed"}
        )

    def mark_finding_expected(
        self, finding_key: str, expected: bool = True
    ) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.mark_finding_expected(finding_key, expected=expected)
            if controller
            else {"status": "closed"}
        )

    def recheck_device_port(self, ip: str, port: int) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.recheck_device_port(ip, port)
            if controller
            else {"status": "closed"}
        )

    def export_html(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_html(scan_id=scan_id) if controller else {"status": "closed"}

    def export_pdf(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_pdf(scan_id=scan_id) if controller else {"status": "closed"}

    def copy_support_summary(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.copy_support_summary(scan_id=scan_id)
            if controller
            else {"status": "closed", "text": ""}
        )

    def clear_results(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.clear_results() if controller else {"status": "closed"}

    def shutdown(self) -> None:
        controller = _controller_for(self)
        if controller is None:
            return
        controller.shutdown()
        with _CONTROLLER_LOCK:
            _CONTROLLERS.pop(self._controller_id, None)