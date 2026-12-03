"""HTML, PDF, and plain-text report generation."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Iterable
import unicodedata

from fpdf import FPDF
from fpdf.enums import MethodReturnValue
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..core.analyzer import analyze_open_ports, generate_action_plan, resolve_device_name
from ..core.troubleshooter import run_quick_troubleshoot
from ..gui.copy import EMPTY_STATES, TROUBLESHOOTER_STEPPER_LABELS
from ..gui.theme import RGB


_GLOSSARY: tuple[tuple[str, str], ...] = (
    (
        "Speed (Avg Latency)",
        "How long devices take to respond on average. Under 50 ms feels fast and responsive.",
    ),
    (
        "Stability (Max Latency)",
        "The slowest response measured; big jumps above the average indicate lag spikes.",
    ),
    (
        "Packet loss",
        "The share of network checks that received no answer. Healthy links stay at 0%.",
    ),
    (
        "Device health",
        "Whether discovered devices respond normally instead of slowing down or going offline.",
    ),
    (
        "Security (Open ports)",
        "Network services accepting connections, plus alerts for unfamiliar new devices.",
    ),
    (
        "MAC Address",
        "A unique hardware identifier assigned to each device's network adapter.",
    ),
)

_READINESS_LABELS: tuple[tuple[str, str], ...] = (
    ("video_calls", "Video calls"),
    ("online_gaming", "Online gaming"),
    ("hd_streaming", "HD streaming"),
    ("web_browsing", "Web browsing"),
)

_RADAR_AXES: tuple[tuple[str, str], ...] = (
    ("speed", "Speed"),
    ("stability", "Stability"),
    ("packet_loss", "Packet loss"),
    ("device_health", "Device health"),
    ("security", "Security"),
)

_SEVERITY_RANK = {"High": 0, "Medium": 1, "Info": 2}
_BASELINE_HYGIENE = (
    "Keep the router firewall enabled and block unsolicited inbound traffic.",
    "Use long, unique passwords on your router and local devices.",
)


def _as_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _num(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _metric(device: dict[str, object], *keys: str) -> float | None:
    for key in keys:
        parsed = _num(device.get(key))
        if parsed is not None:
            return parsed
    return None


def _fmt_num(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    if abs(value - round(value)) < 0.05:
        return str(int(round(value)))
    return f"{value:.{digits}f}"


def _clamp_score(value: float) -> int:
    return int(round(max(0.0, min(100.0, value))))


def _tone_for_status(status: str) -> str:
    lowered = status.strip().lower()
    if lowered in {"healthy", "ready", "excellent", "ok"}:
        return "ok"
    if lowered in {"slow", "limited", "medium", "good", "fair"}:
        return "warn"
    if lowered in {"unreachable", "not ready", "high", "needs attention", "poor"}:
        return "bad"
    if lowered == "info":
        return "info"
    return "neutral"


def _tone_for_score(score: float | None) -> str:
    if score is None:
        return "neutral"
    if score >= 75:
        return "ok"
    if score >= 50:
        return "warn"
    return "bad"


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


def _radar_axes_for_report(
    device_rows: list[dict[str, object]],
    provided_axes: object = None,
) -> list[dict[str, object]]:
    if isinstance(provided_axes, dict) and all(
        key in provided_axes for key, _ in _RADAR_AXES
    ):
        return [
            {
                "key": key,
                "label": label,
                "score": _clamp_score(_num(provided_axes.get(key)) or 0.0),
                "tone": _tone_for_score(_num(provided_axes.get(key))),
            }
            for key, label in _RADAR_AXES
        ]

    if not device_rows:
        return [
            {"key": key, "label": label, "score": 0, "tone": "neutral"}
            for key, label in _RADAR_AXES
        ]

    reachable_latencies: list[float] = []
    reachable_maximums: list[float] = []
    jitter_spreads: list[float] = []
    losses: list[float] = []
    unreachable_count = 0
    health_weight_sum = 0.0
    high_ports = 0
    medium_ports = 0
    new_devices = 0

    for device in device_rows:
        raw_loss = _metric(device, "packet_loss_pct", "packet_loss")
        loss = min(100.0, max(0.0, raw_loss)) if raw_loss is not None else 0.0
        avg = _metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        if avg is not None and avg < 0.0:
            avg = 0.0
        maximum = _metric(device, "max_latency_ms", "max_latency")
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
            health_weight_sum += 0.5
        else:
            health_weight_sum += 1.0

        if reachable and avg is not None:
            resolved_max = max(avg, maximum) if maximum is not None else avg
            reachable_latencies.append(avg)
            reachable_maximums.append(resolved_max)
            jitter_spreads.append(max(0.0, resolved_max - avg))

        for advisory in analyze_open_ports(_normalize_ports(device.get("open_ports"))):
            if advisory["risk"] == "High":
                high_ports += 1
            elif advisory["risk"] == "Medium":
                medium_ports += 1
        if device.get("is_new"):
            new_devices += 1

    reachable_count = len(device_rows) - unreachable_count
    avg_latency = (
        sum(reachable_latencies) / len(reachable_latencies)
        if reachable_latencies
        else None
    )
    if avg_latency is None:
        speed = 0
    elif avg_latency <= 10.0:
        speed = 100
    elif avg_latency <= 25.0:
        speed = _clamp_score(100.0 - (avg_latency - 10.0) * (5.0 / 15.0))
    elif avg_latency <= 50.0:
        speed = _clamp_score(95.0 - (avg_latency - 25.0) * (15.0 / 25.0))
    elif avg_latency <= 100.0:
        speed = _clamp_score(80.0 - (avg_latency - 50.0) * (30.0 / 50.0))
    elif avg_latency <= 250.0:
        speed = _clamp_score(50.0 - (avg_latency - 100.0) * (50.0 / 150.0))
    else:
        speed = 0

    if not jitter_spreads:
        stability = 0
    else:
        effective_spread = (sum(jitter_spreads) / len(jitter_spreads)) * 0.5 + max(jitter_spreads) * 0.5
        if effective_spread <= 10.0:
            spread_score = 100.0 - effective_spread * 0.5
        elif effective_spread <= 30.0:
            spread_score = 95.0 - (effective_spread - 10.0) * 0.75
        elif effective_spread <= 100.0:
            spread_score = 80.0 - (effective_spread - 30.0) * (45.0 / 70.0)
        else:
            spread_score = max(0.0, 35.0 - (effective_spread - 100.0) * 0.35)
        spike_penalty = min(30.0, max(0.0, max(reachable_maximums) - 80.0) * 0.15)
        stability = _clamp_score(spread_score - spike_penalty)

    if reachable_count == 0:
        packet_loss = 0
    else:
        effective_loss = (sum(losses) / len(losses)) * 0.6 + max(losses) * 0.4
        if effective_loss <= 0.0:
            packet_loss = 100
        elif effective_loss <= 1.0:
            packet_loss = _clamp_score(100.0 - effective_loss * 15.0)
        elif effective_loss <= 5.0:
            packet_loss = _clamp_score(85.0 - (effective_loss - 1.0) * (35.0 / 4.0))
        elif effective_loss <= 15.0:
            packet_loss = _clamp_score(50.0 - (effective_loss - 5.0) * (30.0 / 10.0))
        elif effective_loss < 30.0:
            packet_loss = _clamp_score(20.0 - (effective_loss - 15.0) * (20.0 / 15.0))
        else:
            packet_loss = 0

    device_health = _clamp_score(health_weight_sum / len(device_rows) * 100.0)
    security = _clamp_score(100.0 - high_ports * 25.0 - medium_ports * 10.0 - new_devices * 15.0)
    score_map = {
        "speed": speed,
        "stability": stability,
        "packet_loss": packet_loss,
        "device_health": device_health,
        "security": security,
    }
    return [
        {
            "key": key,
            "label": label,
            "score": score_map[key],
            "tone": _tone_for_score(score_map[key]),
        }
        for key, label in _RADAR_AXES
    ]


def _format_devices(
    device_rows: list[dict[str, object]],
    ping_results: dict[str, object],
) -> tuple[list[dict[str, object]], dict[str, str]]:
    formatted: list[dict[str, object]] = []
    avg_values: list[float] = []
    max_values: list[float] = []
    loss_values: list[float] = []

    for device in device_rows:
        name = resolve_device_name(device)
        vendor = str(device.get("vendor") or "").strip()
        role = str(device.get("device_role") or device.get("role") or "").strip()
        vendor_role = " · ".join(
            part for part in (vendor, role) if part and part.lower() != "unknown"
        ) or "Local device"
        ip_address = str(device.get("ip_address") or "Unknown")
        mac_address = str(device.get("mac_address") or "Unknown")
        loss = _metric(device, "packet_loss_pct", "packet_loss")
        loss_val = min(100.0, max(0.0, loss)) if loss is not None else 0.0
        avg = _metric(device, "avg_latency_ms", "avg_latency", "latency_ms")
        maximum = _metric(device, "max_latency_ms", "max_latency")
        raw_status = str(device.get("status") or "").strip()
        reachable = (
            device.get("host_up") is not False
            and raw_status.lower() != "unreachable"
            and loss_val < 100.0
        )
        status = raw_status or ("Healthy" if reachable else "Unreachable")
        loss_values.append(100.0 if not reachable else loss_val)
        if reachable and avg is not None:
            avg_values.append(max(0.0, avg))
        if reachable and maximum is not None:
            max_values.append(max(0.0, maximum))
        elif reachable and avg is not None:
            max_values.append(max(0.0, avg))

        formatted.append({
            "name": name,
            "vendor_role": vendor_role,
            "ip_address": ip_address,
            "mac_address": mac_address,
            "is_new": bool(device.get("is_new")),
            "avg_display": f"{_fmt_num(avg)} ms" if reachable and avg is not None else "—",
            "max_display": f"{_fmt_num(maximum)} ms" if reachable and maximum is not None else "—",
            "loss_display": f"{_fmt_num(100.0 if not reachable else loss_val)}%",
            "status": status,
            "status_tone": _tone_for_status(status),
        })

    fallback_avg = _num(ping_results.get("average_latency_ms"))
    fallback_loss = _num(ping_results.get("average_packet_loss"))
    avg_latency = (sum(avg_values) / len(avg_values)) if avg_values else fallback_avg
    peak_latency = max(max_values) if max_values else avg_latency
    avg_loss = (sum(loss_values) / len(loss_values)) if loss_values else fallback_loss
    kpis = {
        "devices_found": str(len(device_rows)),
        "avg_latency": f"{_fmt_num(avg_latency)} ms" if avg_latency is not None else "—",
        "peak_latency": f"{_fmt_num(peak_latency)} ms" if peak_latency is not None else "—",
        "avg_loss": f"{_fmt_num(avg_loss)}%" if avg_loss is not None else "—",
    }
    return formatted, kpis


def _troubleshoot_summary(troubleshoot: dict[str, object]) -> dict[str, object] | None:
    if not troubleshoot:
        return None
    hops = _as_dict(troubleshoot.get("hops"))
    hop_items: list[dict[str, str]] = []
    if hops:
        adapter = _as_dict(hops.get("adapter"))
        gateway = _as_dict(hops.get("gateway"))
        internet = _as_dict(hops.get("internet"))
        dns = _as_dict(hops.get("dns"))

        wifi_label, router_label, isp_label = TROUBLESHOOTER_STEPPER_LABELS
        adapter_ok = bool(adapter.get("connected"))
        adapter_detail = (
            str(adapter.get("interface") or adapter.get("ip_address") or "Active adapter")
            if adapter_ok
            else "No active adapter found"
        )
        hop_items.append({
            "label": wifi_label,
            "status": "Ready" if adapter_ok else "Not ready",
            "tone": "ok" if adapter_ok else "bad",
            "detail": adapter_detail,
        })

        gw_ok = bool(gateway.get("reachable"))
        gw_lat = _num(gateway.get("avg_latency_ms"))
        gw_detail = (
            f"{gateway.get('ip_address') or 'Gateway'} · {_fmt_num(gw_lat)} ms"
            if gw_ok and gw_lat is not None
            else (str(gateway.get("ip_address") or "No reply from router"))
        )
        hop_items.append({
            "label": router_label,
            "status": "Ready" if gw_ok else "Not ready",
            "tone": "ok" if gw_ok else "bad",
            "detail": gw_detail,
        })

        net_ok = bool(internet.get("reachable"))
        dns_ok = bool(dns.get("resolved"))
        net_lat = _num(internet.get("avg_latency_ms"))
        if net_ok and dns_ok:
            isp_status, isp_tone = "Ready", "ok"
            isp_detail = f"Probe {_fmt_num(net_lat)} ms · DNS ok" if net_lat is not None else "Online · DNS ok"
        elif net_ok:
            isp_status, isp_tone = "Limited", "warn"
            isp_detail = "Probe responded, DNS failed"
        else:
            isp_status, isp_tone = "Not ready", "bad"
            isp_detail = "No reply from probe"
        hop_items.append({
            "label": isp_label,
            "status": isp_status,
            "tone": isp_tone,
            "detail": isp_detail,
        })

    return {
        "verdict_title": str(troubleshoot.get("verdict_title") or "Connection check"),
        "explanation": str(troubleshoot.get("explanation") or ""),
        "recommended_actions": [
            str(item) for item in troubleshoot.get("recommended_actions", []) if item
        ],
        "hops": hop_items,
    }


def _report_context(
    devices: Iterable[dict[str, object]],
    network_info: dict[str, object] | None,
    ping_results: dict[str, object] | None,
    recommendations: Iterable[str],
    scan_metadata: dict[str, object] | None,
    action_plan: dict[str, object] | None,
    troubleshoot_result: dict[str, object] | None,
) -> dict[str, object]:
    device_rows = list(devices)
    network = network_info or {}
    metadata = scan_metadata or {}
    plan = action_plan if action_plan is not None else generate_action_plan(
        device_rows,
        previous_summary=_as_dict(metadata.get("previous_summary")) or None,
    )
    health = _as_dict(plan.get("health"))
    readiness = _as_dict(health.get("activity_readiness"))
    badges = []
    for key, label in _READINESS_LABELS:
        status = str(_as_dict(readiness.get(key)).get("status", "Not ready"))
        badges.append({
            "label": label,
            "status": status,
            "tone": _tone_for_status(status),
        })

    raw_recs = [
        item for item in (plan.get("recommendations") or []) if isinstance(item, dict)
    ]
    raw_recs.sort(key=lambda item: _SEVERITY_RANK.get(str(item.get("severity", "Info")), 3))

    top_actions_raw = plan.get("top_actions")
    top_actions_list = (
        [str(item) for item in top_actions_raw if item][:3]
        if isinstance(top_actions_raw, (list, tuple))
        else []
    )
    action_items: list[dict[str, str]] = []
    seen_fixes: set[str] = set()
    for item in raw_recs:
        if item.get("severity") == "Info":
            continue
        fix_step = str(item.get("fix_step") or "")
        if not fix_step or fix_step in seen_fixes:
            continue
        if top_actions_list and fix_step not in top_actions_list:
            continue
        seen_fixes.add(fix_step)
        action_items.append({
            "title": str(item.get("title") or "Recommended action"),
            "reason": str(item.get("explanation") or ""),
            "fix_step": fix_step,
        })
        if len(action_items) == 3:
            break
    for step in top_actions_list:
        if len(action_items) == 3:
            break
        if step not in seen_fixes:
            seen_fixes.add(step)
            action_items.append({"title": step, "reason": "", "fix_step": ""})

    if not top_actions_list:
        top_actions_list = [item["fix_step"] or item["title"] for item in action_items]

    hygiene_reminders: list[str] = []
    security_advisories: list[dict[str, str]] = []
    for item in raw_recs:
        severity = str(item.get("severity") or "Info")
        title = str(item.get("title") or "Recommendation")
        explanation = str(item.get("explanation") or "")
        fix_step = str(item.get("fix_step") or "")
        ip_address = str(item.get("ip_address") or "")
        port = item.get("port")
        is_baseline = (
            severity == "Info"
            and not ip_address
            and port is None
            and ("firewall" in title.lower() or "password" in title.lower())
        )
        if is_baseline:
            hygiene_reminders.append(fix_step or title)
            continue
        port_suffix = f" (port {port})" if port is not None else ""
        security_advisories.append({
            "severity": severity,
            "tone": _tone_for_status(severity),
            "service_label": f"{title}{port_suffix}",
            "host": ip_address,
            "meaning": explanation or title,
            "fix_step": fix_step,
        })

    for recommendation in recommendations:
        text = str(recommendation or "").strip()
        if not text:
            continue
        if not any(
            text in f"{entry['service_label']} {entry['meaning']} {entry['fix_step']}"
            for entry in security_advisories
        ):
            security_advisories.append({
                "severity": "Info",
                "tone": "info",
                "service_label": "Recommendation",
                "host": "",
                "meaning": text,
                "fix_step": "",
            })
    security_advisories.sort(
        key=lambda entry: _SEVERITY_RANK.get(entry["severity"], 3)
    )
    if not hygiene_reminders:
        hygiene_reminders = list(_BASELINE_HYGIENE)

    score_num = _num(health.get("score"))
    score_val = int(round(score_num)) if score_num is not None else None
    health_label = str(health.get("label") or "Not available")
    if not device_rows:
        health_verdict = EMPTY_STATES["devices"]["message"]
    elif score_val is not None and score_val >= 90:
        health_verdict = "Your local network is fast and responsive with no major bottlenecks."
    elif score_val is not None and score_val >= 75:
        health_verdict = "Your local network is steady and performing well."
    elif score_val is not None and score_val >= 50:
        health_verdict = "Your network has some slow responses or issues worth checking."
    else:
        health_verdict = "Your network shows noticeable latency, packet loss, or device issues."

    formatted_devices, kpis = _format_devices(device_rows, ping_results or {})
    duration_num = _num(metadata.get("duration_sec"))
    duration_display = f"{_fmt_num(duration_num)} s" if duration_num is not None else "—"

    logo_path = Path(__file__).resolve().parents[2] / "assets" / "logo.png"
    logo_data_uri = ""
    if logo_path.is_file():
        encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
        logo_data_uri = f"data:image/png;base64,{encoded}"

    # Reuse passed troubleshoot state (even {}) during exports so report previews avoid blocking network probes.
    troubleshoot = (
        troubleshoot_result
        if troubleshoot_result is not None
        else run_quick_troubleshoot()
    )
    return {
        "report_title": "BLIP Network Report",
        "logo_path": logo_path,
        "logo_data_uri": logo_data_uri,
        "generated_at": datetime.now(timezone.utc).astimezone().strftime(
            "%Y-%m-%d %H:%M %Z"
        ),
        "devices": device_rows,
        "formatted_devices": formatted_devices,
        "kpis": kpis,
        "network_info": network,
        "ping_results": ping_results or {},
        "scan_metadata": metadata,
        "subnet": network.get("subnet") or metadata.get("subnet") or "Unknown",
        "local_ip": network.get("ip_address") or "Unknown",
        "duration": metadata.get("duration_sec", "—"),
        "duration_display": duration_display,
        "action_plan": plan,
        "health": health,
        "health_score": score_val if score_val is not None else "—",
        "health_label": health_label,
        "health_tone": _tone_for_score(score_num),
        "health_verdict": health_verdict,
        "trend_summary": plan.get("trend_summary", "No scan-over-scan comparison available."),
        "radar_axes": _radar_axes_for_report(device_rows, plan.get("radar_axes")),
        "top_actions": top_actions_list,
        "action_items": action_items,
        "readiness_badges": badges,
        "security_findings": raw_recs,
        "security_advisories": security_advisories,
        "hygiene_reminders": hygiene_reminders,
        "troubleshoot_result": troubleshoot,
        "troubleshoot_summary": _troubleshoot_summary(troubleshoot),
        "glossary": _GLOSSARY,
    }


def default_report_filename(
    extension: str,
    timestamp: datetime | None = None,
) -> str:
    """Build a Windows-safe default export filename with local date and time."""
    ext = extension.lstrip(".").lower() or "pdf"
    moment = timestamp if timestamp is not None else datetime.now().astimezone()
    return f"blip_report_{moment.strftime('%Y-%m-%d_%H-%M-%S')}.{ext}"


def generate_html_report(
    devices: Iterable[dict[str, object]],
    output_path: str | Path = "blip_report.html",
    network_info: dict[str, object] | None = None,
    ping_results: dict[str, object] | None = None,
    recommendations: Iterable[str] = (),
    scan_metadata: dict[str, object] | None = None,
    action_plan: dict[str, object] | None = None,
    troubleshoot_result: dict[str, object] | None = None,
) -> Path:
    """Render a complete self-contained HTML report using the iOS-styled template."""
    template_dir = Path(__file__).parents[2] / "templates"
    environment = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = environment.get_template("report_template.html")
    context = _report_context(
        devices,
        network_info,
        ping_results,
        recommendations,
        scan_metadata,
        action_plan,
        troubleshoot_result,
    )
    output = Path(output_path)
    output.write_text(template.render(**context), encoding="utf-8")
    return output


class _BlipReportPDF(FPDF):
    """A4 Portrait report canvas with subtle iOS hairline page footer."""

    font_family_name = "Helvetica"
    unicode_font = False

    def footer(self) -> None:
        self.set_y(-12)
        self.set_draw_color(*RGB["divider"])
        self.set_line_width(0.25)
        self.line(self.l_margin, self.h - 13, self.w - self.r_margin, self.h - 13)
        self.set_font(self.font_family_name, "", 7.5)
        self.set_text_color(*RGB["text_muted"])
        footer_text = f"BLIP Network Monitor · Local Report · Page {self.page_no()} of {{nb}}"
        self.cell(0, 5, _pdf_text(footer_text, self.unicode_font), align="C")


def _configure_pdf_fonts(pdf: _BlipReportPDF) -> tuple[str, bool]:
    # Prefer Windows Segoe UI for Unicode readability; fall back to built-in Helvetica when unavailable.
    fonts_dir = Path("C:/Windows/Fonts")
    regular = fonts_dir / "segoeui.ttf"
    bold = fonts_dir / "segoeuib.ttf"
    if regular.is_file() and bold.is_file():
        try:
            pdf.add_font("SegoeUI", "", str(regular))
            pdf.add_font("SegoeUI", "B", str(bold))
            pdf.font_family_name = "SegoeUI"
            pdf.unicode_font = True
            return "SegoeUI", True
        except Exception:
            pass
    pdf.font_family_name = "Helvetica"
    pdf.unicode_font = False
    return "Helvetica", False


def _pdf_text(value: object, unicode_font: bool = False) -> str:
    """Sanitize strings so fpdf2 renders safely with either Segoe UI or Helvetica."""
    # Map curly typography to ASCII and strip glyphs outside Helvetica's Latin-1 range when falling back.
    text = str(value).translate(str.maketrans({
        "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "*", "\u2026": "...",
        "\u2713": "OK", "\u2717": "X",
    }))
    cleaned = "".join(ch for ch in text if ch == "\n" or ord(ch) >= 32)
    if unicode_font:
        return "".join(ch if ord(ch) <= 0xFFFF else "?" for ch in cleaned)
    normalized = unicodedata.normalize("NFKD", cleaned)
    return normalized.encode("latin-1", "replace").decode("latin-1")


def _pdf_rounded_rect(
    pdf: FPDF,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    style: str = "FD",
    radius: float = 3.0,
) -> None:
    try:
        pdf.rect(x, y, w, h, style=style, round_corners=True, corner_radius=radius)
    except TypeError:
        pdf.rect(x, y, w, h, style=style)


def _pdf_ensure_space(pdf: FPDF, needed_mm: float) -> bool:
    if pdf.get_y() + needed_mm > pdf.h - pdf.b_margin:
        pdf.add_page()
        return True
    return False


def _pdf_measure_lines(pdf: _BlipReportPDF, width: float, line_h: float, text: str) -> float:
    safe = _pdf_text(text, pdf.unicode_font)
    return float(
        pdf.multi_cell(
            max(4.0, width),
            line_h,
            safe,
            dry_run=True,
            output=MethodReturnValue.HEIGHT,
        )
    )


def _pdf_draw_brand_logo(pdf: _BlipReportPDF, logo_path: Path, x: float, y: float, size: float = 10.5) -> None:
    if logo_path.is_file():
        try:
            pdf.image(str(logo_path), x=x, y=y, w=size, h=size)
            return
        except Exception:
            pass
    pdf.set_fill_color(*RGB["primary"])
    pdf.set_draw_color(*RGB["primary"])
    pdf.set_line_width(0.2)
    _pdf_rounded_rect(pdf, x, y, size, size, style="F", radius=2.8)
    cx = x + size / 2.0
    cy = y + size / 2.0
    pdf.set_draw_color(255, 255, 255)
    pdf.set_line_width(0.45)
    for r in (size * 0.34, size * 0.21):
        pdf.ellipse(cx - r, cy - r, r * 2, r * 2, style="D")
    pdf.set_fill_color(255, 255, 255)
    dot_r = size * 0.08
    pdf.ellipse(cx - dot_r, cy - dot_r, dot_r * 2, dot_r * 2, style="F")


def _pdf_draw_pill(
    pdf: _BlipReportPDF,
    x: float,
    y: float,
    label: str,
    tone: str,
) -> float:
    safe_label = _pdf_text(label, pdf.unicode_font)
    pdf.set_font(pdf.font_family_name, "B", 7.5)
    text_w = pdf.get_string_width(safe_label)
    pill_w = max(14.0, text_w + 7.5)
    pill_h = 5.2
    pdf.set_fill_color(*RGB.get(f"{tone}_bg", RGB["neutral_bg"]))
    pdf.set_draw_color(*RGB.get(f"{tone}_border", RGB["neutral_border"]))
    pdf.set_line_width(0.2)
    _pdf_rounded_rect(pdf, x, y, pill_w, pill_h, style="FD", radius=2.4)
    pdf.set_fill_color(*RGB.get(f"{tone}_solid", RGB["text_muted"]))
    pdf.ellipse(x + 2.2, y + 1.9, 1.4, 1.4, style="F")
    pdf.set_text_color(*RGB.get(f"{tone}_fg", RGB["neutral_fg"]))
    pdf.set_xy(x + 4.3, y + 0.6)
    pdf.cell(pill_w - 5.5, 4.0, safe_label)
    return pill_w


def _pdf_section_heading(pdf: _BlipReportPDF, title: str, min_follow_mm: float = 18.0) -> None:
    _pdf_ensure_space(pdf, 10.0 + min_follow_mm)
    pdf.set_font(pdf.font_family_name, "B", 11)
    pdf.set_text_color(*RGB["text"])
    pdf.set_x(pdf.l_margin)
    pdf.cell(0, 6.5, _pdf_text(title, pdf.unicode_font), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.0)


def _pdf_draw_devices_table(
    pdf: _BlipReportPDF,
    formatted_devices: list[dict[str, object]],
) -> None:
    usable_w = 182.0
    headers = ["Device", "IP / MAC", "Avg Latency", "Max Latency", "Packet Loss", "Status"]
    widths = [58.0, 42.0, 21.0, 21.0, 18.0, 22.0]
    aligns = ["L", "L", "R", "R", "R", "L"]

    def draw_header() -> None:
        y = pdf.get_y()
        x = pdf.l_margin
        pdf.set_fill_color(*RGB["card_inset"])
        pdf.set_draw_color(*RGB["border"])
        pdf.set_line_width(0.25)
        pdf.rect(x, y, usable_w, 7.0, style="FD")
        pdf.set_font(pdf.font_family_name, "B", 7.5)
        pdf.set_text_color(*RGB["text_secondary"])
        for header, width, align in zip(headers, widths, aligns):
            pdf.set_xy(x + 1.5, y + 1.3)
            pdf.cell(width - 3.0, 4.4, _pdf_text(header, pdf.unicode_font), align=align)
            x += width
        pdf.set_xy(pdf.l_margin, y + 7.0)

    _pdf_ensure_space(pdf, 18.0)
    draw_header()

    if not formatted_devices:
        y = pdf.get_y()
        pdf.set_fill_color(*RGB["card"])
        pdf.set_draw_color(*RGB["border"])
        pdf.rect(pdf.l_margin, y, usable_w, 8.5, style="FD")
        pdf.set_font(pdf.font_family_name, "", 8.5)
        pdf.set_text_color(*RGB["text_muted"])
        pdf.set_xy(pdf.l_margin + 2.0, y + 2.0)
        pdf.cell(usable_w - 4.0, 4.5, "No devices were discovered.")
        pdf.set_xy(pdf.l_margin, y + 8.5)
        pdf.ln(3.0)
        return

    for device in formatted_devices:
        name_text = str(device["name"])
        if device["is_new"]:
            name_text = f"{name_text} [NEW]"
        meta_text = str(device["vendor_role"])
        pdf.set_font(pdf.font_family_name, "B", 8)
        name_h = _pdf_measure_lines(pdf, widths[0] - 3.0, 3.8, name_text)
        pdf.set_font(pdf.font_family_name, "", 7)
        meta_h = _pdf_measure_lines(pdf, widths[0] - 3.0, 3.4, meta_text)
        row_h = max(10.5, name_h + meta_h + 3.2)

        # Measure wrapped row height up front and redraw table headers cleanly after page breaks.
        if pdf.get_y() + row_h > pdf.h - pdf.b_margin:
            pdf.add_page()
            draw_header()

        y = pdf.get_y()
        x = pdf.l_margin
        pdf.set_fill_color(*RGB["card"])
        pdf.set_draw_color(*RGB["border"])
        pdf.set_line_width(0.2)
        pdf.rect(x, y, usable_w, row_h, style="FD")

        pdf.set_xy(x + 1.5, y + 1.5)
        pdf.set_font(pdf.font_family_name, "B", 8)
        pdf.set_text_color(*RGB["text"])
        pdf.multi_cell(widths[0] - 3.0, 3.8, _pdf_text(name_text, pdf.unicode_font))
        pdf.set_x(x + 1.5)
        pdf.set_font(pdf.font_family_name, "", 7)
        pdf.set_text_color(*RGB["text_muted"])
        pdf.multi_cell(widths[0] - 3.0, 3.4, _pdf_text(meta_text, pdf.unicode_font))
        x += widths[0]

        pdf.set_xy(x + 1.5, y + 1.6)
        pdf.set_font(pdf.font_family_name, "", 7.5)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(widths[1] - 3.0, 3.8, _pdf_text(device["ip_address"], pdf.unicode_font))
        pdf.set_xy(x + 1.5, y + 5.4)
        pdf.set_font(pdf.font_family_name, "", 7)
        pdf.set_text_color(*RGB["text_muted"])
        pdf.cell(widths[1] - 3.0, 3.4, _pdf_text(device["mac_address"], pdf.unicode_font))
        x += widths[1]

        pdf.set_font(pdf.font_family_name, "", 8)
        pdf.set_text_color(*RGB["text"])
        for val, width in (
            (device["avg_display"], widths[2]),
            (device["max_display"], widths[3]),
            (device["loss_display"], widths[4]),
        ):
            pdf.set_xy(x + 1.5, y + (row_h - 4.0) / 2.0)
            pdf.cell(width - 3.0, 4.0, _pdf_text(val, pdf.unicode_font), align="R")
            x += width

        tone = str(device["status_tone"])
        dot_color = RGB.get(f"{tone}_solid", RGB["text_muted"])
        fg_color = RGB.get(f"{tone}_fg", RGB["neutral_fg"])
        dot_y = y + row_h / 2.0 - 0.75
        pdf.set_fill_color(*dot_color)
        pdf.ellipse(x + 2.0, dot_y, 1.5, 1.5, style="F")
        pdf.set_xy(x + 4.4, y + (row_h - 4.0) / 2.0)
        pdf.set_font(pdf.font_family_name, "B", 7.5)
        pdf.set_text_color(*fg_color)
        pdf.cell(widths[5] - 5.5, 4.0, _pdf_text(device["status"], pdf.unicode_font))

        pdf.set_xy(pdf.l_margin, y + row_h)
    pdf.ln(3.5)


def generate_pdf_report(
    devices: Iterable[dict[str, object]],
    output_path: str | Path = "blip_report.pdf",
    network_info: dict[str, object] | None = None,
    ping_results: dict[str, object] | None = None,
    recommendations: Iterable[str] = (),
    scan_metadata: dict[str, object] | None = None,
    action_plan: dict[str, object] | None = None,
    troubleshoot_result: dict[str, object] | None = None,
) -> Path:
    """Create a print-ready A4 Portrait PDF report using the BLIP iOS design tokens."""
    context = _report_context(
        devices,
        network_info,
        ping_results,
        recommendations,
        scan_metadata,
        action_plan,
        troubleshoot_result,
    )
    pdf = _BlipReportPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(14.0, 14.0, 14.0)
    pdf.set_auto_page_break(auto=True, margin=16.0)
    pdf.alias_nb_pages()
    font_name, unicode_font = _configure_pdf_fonts(pdf)
    usable_w = 182.0
    left = 14.0

    pdf.add_page()

    # Header card (clean iOS white surface + square logo + metadata)
    header_y = pdf.get_y()
    header_h = 22.0
    pdf.set_fill_color(*RGB["card"])
    pdf.set_draw_color(*RGB["border"])
    pdf.set_line_width(0.25)
    _pdf_rounded_rect(pdf, left, header_y, usable_w, header_h, style="FD", radius=3.5)
    _pdf_draw_brand_logo(pdf, context["logo_path"], left + 4.5, header_y + 5.5, size=11.0)
    pdf.set_xy(left + 18.5, header_y + 4.5)
    pdf.set_font(font_name, "B", 15)
    pdf.set_text_color(*RGB["text"])
    pdf.cell(90, 6.5, _pdf_text(context["report_title"], unicode_font))
    pdf.set_xy(left + 18.5, header_y + 11.8)
    pdf.set_font(font_name, "", 8.5)
    pdf.set_text_color(*RGB["text_secondary"])
    pdf.cell(
        158,
        4.5,
        _pdf_text(
            f"Generated: {context['generated_at']}  ·  Local IP: {context['local_ip']}  ·  Subnet: {context['subnet']}  ·  Duration: {context['duration_display']}",
            unicode_font,
        ),
    )
    pdf.set_xy(left, header_y + header_h + 4.0)

    # Section 1: Executive Summary & 5-Axis Network Health
    _pdf_section_heading(pdf, "Executive Summary & 5-Axis Network Health", min_follow_mm=68.0)
    card_y = pdf.get_y()
    pdf.set_font(font_name, "", 8.5)
    verdict_h = _pdf_measure_lines(pdf, usable_w - 9.0, 4.2, context["health_verdict"])
    trend_text = f"Scan-over-scan trend: {context['trend_summary']}"
    trend_h = _pdf_measure_lines(pdf, usable_w - 9.0, 4.0, trend_text)
    card_h = 15.0 + verdict_h + trend_h + 17.0 + 26.0 + 17.0

    _pdf_ensure_space(pdf, card_h + 2.0)
    card_y = pdf.get_y()
    pdf.set_fill_color(*RGB["card"])
    pdf.set_draw_color(*RGB["border"])
    pdf.set_line_width(0.25)
    _pdf_rounded_rect(pdf, left, card_y, usable_w, card_h, style="FD", radius=3.5)

    pdf.set_xy(left + 4.5, card_y + 4.0)
    pdf.set_font(font_name, "B", 20)
    pdf.set_text_color(*RGB["primary"])
    score_str = _pdf_text(f"{context['health_score']}", unicode_font)
    score_w = pdf.get_string_width(score_str)
    pdf.cell(score_w + 1.0, 8.0, score_str)
    pdf.set_font(font_name, "B", 10)
    pdf.set_text_color(*RGB["text_muted"])
    pdf.cell(14.0, 8.0, "/100")
    _pdf_draw_pill(pdf, left + 4.5 + score_w + 16.0, card_y + 5.4, str(context["health_label"]), str(context["health_tone"]))

    y_cur = card_y + 13.5
    pdf.set_xy(left + 4.5, y_cur)
    pdf.set_font(font_name, "B", 8.5)
    pdf.set_text_color(*RGB["text"])
    pdf.multi_cell(usable_w - 9.0, 4.2, _pdf_text(context["health_verdict"], unicode_font))
    y_cur = pdf.get_y() + 1.0
    pdf.set_xy(left + 4.5, y_cur)
    pdf.set_font(font_name, "", 8)
    pdf.set_text_color(*RGB["text_secondary"])
    pdf.multi_cell(usable_w - 9.0, 4.0, _pdf_text(trend_text, unicode_font))
    y_cur = pdf.get_y() + 3.0

    # 4 KPI tiles
    kpis = context["kpis"]
    kpi_items = (
        ("Devices Found", kpis["devices_found"]),
        ("Average Latency", kpis["avg_latency"]),
        ("Peak Max Latency", kpis["peak_latency"]),
        ("Average Packet Loss", kpis["avg_loss"]),
    )
    tile_gap = 3.0
    tile_w = (usable_w - 9.0 - tile_gap * 3.0) / 4.0
    for idx, (label, val) in enumerate(kpi_items):
        tx = left + 4.5 + idx * (tile_w + tile_gap)
        pdf.set_fill_color(*RGB["card_inset"])
        pdf.set_draw_color(*RGB["border"])
        _pdf_rounded_rect(pdf, tx, y_cur, tile_w, 13.0, style="FD", radius=2.2)
        pdf.set_xy(tx + 2.5, y_cur + 2.0)
        pdf.set_font(font_name, "", 7)
        pdf.set_text_color(*RGB["text_muted"])
        pdf.cell(tile_w - 5.0, 3.5, _pdf_text(label, unicode_font))
        pdf.set_xy(tx + 2.5, y_cur + 6.0)
        pdf.set_font(font_name, "B", 11)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(tile_w - 5.0, 5.0, _pdf_text(val, unicode_font))
    y_cur += 16.0

    # 5-Axis Horizontal Breakdown Bars
    axes = context["radar_axes"]
    box_h = 23.0
    pdf.set_fill_color(*RGB["card_inset"])
    pdf.set_draw_color(*RGB["border"])
    _pdf_rounded_rect(pdf, left + 4.5, y_cur, usable_w - 9.0, box_h, style="FD", radius=2.2)
    col_w = (usable_w - 15.0) / 2.0
    for idx, axis in enumerate(axes):
        col = idx % 2
        row = idx // 2
        ax_x = left + 7.5 + col * (col_w + 3.0)
        ax_y = y_cur + 2.6 + row * 6.4
        pdf.set_xy(ax_x, ax_y)
        pdf.set_font(font_name, "", 7.5)
        pdf.set_text_color(*RGB["text_secondary"])
        pdf.cell(23.0, 4.0, _pdf_text(axis["label"], unicode_font))
        bar_x = ax_x + 24.0
        bar_w = col_w - 36.0
        pdf.set_fill_color(*RGB["track"])
        _pdf_rounded_rect(pdf, bar_x, ax_y + 1.2, bar_w, 1.8, style="F", radius=0.9)
        fill_w = max(0.0, bar_w * float(axis["score"]) / 100.0)
        if fill_w > 0.0:
            tone = str(axis["tone"])
            bar_color = (
                RGB["bad_solid"] if tone == "bad"
                else RGB["warn_solid"] if tone == "warn"
                else RGB["primary"]
            )
            pdf.set_fill_color(*bar_color)
            _pdf_rounded_rect(pdf, bar_x, ax_y + 1.2, max(1.6, fill_w), 1.8, style="F", radius=0.9)
        pdf.set_xy(bar_x + bar_w + 1.5, ax_y)
        pdf.set_font(font_name, "B", 7.5)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(10.0, 4.0, f"{axis['score']}%", align="R")
    y_cur += box_h + 3.0

    # Activity Readiness Row
    badges = context["readiness_badges"]
    r_w = (usable_w - 9.0 - tile_gap * 3.0) / 4.0
    for idx, badge in enumerate(badges):
        rx = left + 4.5 + idx * (r_w + tile_gap)
        pdf.set_fill_color(*RGB["card_inset"])
        pdf.set_draw_color(*RGB["border"])
        _pdf_rounded_rect(pdf, rx, y_cur, r_w, 12.5, style="FD", radius=2.2)
        pdf.set_xy(rx + 2.5, y_cur + 1.8)
        pdf.set_font(font_name, "B", 7.5)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(r_w - 5.0, 3.8, _pdf_text(badge["label"], unicode_font))
        _pdf_draw_pill(pdf, rx + 2.5, y_cur + 6.0, str(badge["status"]), str(badge["tone"]))

    pdf.set_xy(left, card_y + card_h + 4.0)

    # Section 2: Priority actions
    _pdf_section_heading(pdf, "Priority actions", min_follow_mm=16.0)
    if context["action_items"]:
        for idx, item in enumerate(context["action_items"], start=1):
            pdf.set_font(font_name, "B", 8.5)
            t_h = _pdf_measure_lines(pdf, usable_w - 14.0, 4.0, item["title"])
            pdf.set_font(font_name, "", 8)
            r_h = _pdf_measure_lines(pdf, usable_w - 14.0, 3.8, item["reason"]) if item["reason"] else 0.0
            f_h = _pdf_measure_lines(pdf, usable_w - 14.0, 3.8, f"How to fix: {item['fix_step']}") if item["fix_step"] else 0.0
            row_h = max(9.5, t_h + r_h + f_h + 4.5)
            _pdf_ensure_space(pdf, row_h + 2.0)
            y = pdf.get_y()
            pdf.set_fill_color(*RGB["card"])
            pdf.set_draw_color(*RGB["border"])
            _pdf_rounded_rect(pdf, left, y, usable_w, row_h, style="FD", radius=2.5)
            pdf.set_fill_color(*RGB["primary_soft"])
            pdf.ellipse(left + 3.5, y + 2.5, 5.2, 5.2, style="F")
            pdf.set_xy(left + 3.5, y + 2.9)
            pdf.set_font(font_name, "B", 7.5)
            pdf.set_text_color(*RGB["info_fg"])
            pdf.cell(5.2, 4.4, str(idx), align="C")

            pdf.set_xy(left + 10.5, y + 2.2)
            pdf.set_font(font_name, "B", 8.5)
            pdf.set_text_color(*RGB["text"])
            pdf.multi_cell(usable_w - 14.0, 4.0, _pdf_text(item["title"], unicode_font))
            if item["reason"]:
                pdf.set_x(left + 10.5)
                pdf.set_font(font_name, "", 8)
                pdf.set_text_color(*RGB["text_secondary"])
                pdf.multi_cell(usable_w - 14.0, 3.8, _pdf_text(item["reason"], unicode_font))
            if item["fix_step"]:
                pdf.set_x(left + 10.5)
                pdf.set_font(font_name, "", 8)
                pdf.set_text_color(*RGB["text"])
                pdf.multi_cell(usable_w - 14.0, 3.8, _pdf_text(f"How to fix: {item['fix_step']}", unicode_font))
            pdf.set_xy(left, y + row_h + 1.8)
    else:
        _pdf_ensure_space(pdf, 10.0)
        y = pdf.get_y()
        pdf.set_fill_color(*RGB["ok_bg"])
        pdf.set_draw_color(*RGB["ok_border"])
        _pdf_rounded_rect(pdf, left, y, usable_w, 9.0, style="FD", radius=2.5)
        pdf.set_xy(left + 4.0, y + 2.3)
        pdf.set_font(font_name, "B", 8.5)
        pdf.set_text_color(*RGB["ok_fg"])
        pdf.cell(usable_w - 8.0, 4.4, "All clear - nothing needs your attention right now.")
        pdf.set_xy(left, y + 11.5)
    pdf.ln(2.0)

    # Section 3: Connection Check (if troubleshoot_result was provided)
    troubleshoot = context["troubleshoot_summary"]
    if troubleshoot:
        _pdf_section_heading(pdf, "Connection Check", min_follow_mm=28.0)
        hops = troubleshoot.get("hops") or []
        verdict = troubleshoot["verdict_title"]
        explanation = troubleshoot["explanation"]
        pdf.set_font(font_name, "", 8)
        exp_h = _pdf_measure_lines(pdf, usable_w - 8.0, 3.9, explanation) if explanation else 0.0
        sec_h = (15.5 if hops else 0.0) + 8.0 + exp_h + 4.0
        _pdf_ensure_space(pdf, sec_h + 2.0)
        sy = pdf.get_y()
        pdf.set_fill_color(*RGB["card"])
        pdf.set_draw_color(*RGB["border"])
        _pdf_rounded_rect(pdf, left, sy, usable_w, sec_h, style="FD", radius=3.0)
        cur_y = sy + 3.0
        if hops:
            hop_w = (usable_w - 9.0 - 6.0) / 3.0
            for idx, hop in enumerate(hops):
                hx = left + 4.5 + idx * (hop_w + 3.0)
                pdf.set_fill_color(*RGB["card_inset"])
                pdf.set_draw_color(*RGB["border"])
                _pdf_rounded_rect(pdf, hx, cur_y, hop_w, 12.5, style="FD", radius=2.2)
                pdf.set_xy(hx + 2.5, cur_y + 1.8)
                pdf.set_font(font_name, "B", 7.5)
                pdf.set_text_color(*RGB["text"])
                pdf.cell(hop_w - 22.0, 4.0, _pdf_text(hop["label"], unicode_font))
                _pdf_draw_pill(pdf, hx + hop_w - 22.5, cur_y + 1.4, hop["status"], hop["tone"])
                pdf.set_xy(hx + 2.5, cur_y + 7.2)
                pdf.set_font(font_name, "", 7)
                pdf.set_text_color(*RGB["text_muted"])
                pdf.cell(hop_w - 5.0, 3.6, _pdf_text(hop["detail"], unicode_font))
            cur_y += 15.0
        pdf.set_xy(left + 4.5, cur_y)
        pdf.set_font(font_name, "B", 8.5)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(usable_w - 9.0, 4.2, _pdf_text(verdict, unicode_font), new_x="LMARGIN", new_y="NEXT")
        if explanation:
            pdf.set_x(left + 4.5)
            pdf.set_font(font_name, "", 8)
            pdf.set_text_color(*RGB["text_secondary"])
            pdf.multi_cell(usable_w - 9.0, 3.9, _pdf_text(explanation, unicode_font))
        pdf.set_xy(left, sy + sec_h + 3.5)

    # Section 4: Discovered Devices & Ping Statistics
    _pdf_section_heading(pdf, "Discovered Devices & Ping Statistics", min_follow_mm=22.0)
    _pdf_draw_devices_table(pdf, context["formatted_devices"])

    # Section 5: Security & Open Port Advisories
    _pdf_section_heading(pdf, "Security & Open Port Advisories", min_follow_mm=18.0)
    advisories = context["security_advisories"]
    if advisories:
        for item in advisories:
            title_line = item["service_label"]
            if item["host"]:
                title_line = f"{title_line} ({item['host']})"
            pdf.set_font(font_name, "B", 8)
            title_h = _pdf_measure_lines(pdf, usable_w - 28.0, 3.8, title_line)
            pdf.set_font(font_name, "", 7.8)
            meaning_text = f"What this means: {item['meaning']}"
            mean_h = _pdf_measure_lines(pdf, usable_w - 8.0, 3.8, meaning_text)
            fix_text = f"How to fix it: {item['fix_step']}" if item["fix_step"] else ""
            fix_h = _pdf_measure_lines(pdf, usable_w - 8.0, 3.8, fix_text) if fix_text else 0.0
            card_h = max(12.0, title_h + mean_h + fix_h + 6.5)

            _pdf_ensure_space(pdf, card_h + 2.0)
            y = pdf.get_y()
            pdf.set_fill_color(*RGB["card"])
            pdf.set_draw_color(*RGB["border"])
            _pdf_rounded_rect(pdf, left, y, usable_w, card_h, style="FD", radius=2.5)
            pill_w = _pdf_draw_pill(pdf, left + 3.5, y + 2.2, item["severity"], item["tone"])
            pdf.set_xy(left + 5.0 + pill_w, y + 2.8)
            pdf.set_font(font_name, "B", 8)
            pdf.set_text_color(*RGB["text"])
            pdf.multi_cell(usable_w - pill_w - 8.5, 3.8, _pdf_text(title_line, unicode_font))
            pdf.set_xy(left + 3.5, max(y + 8.2, pdf.get_y() + 0.6))
            pdf.set_font(font_name, "", 7.8)
            pdf.set_text_color(*RGB["text_secondary"])
            pdf.multi_cell(usable_w - 7.0, 3.8, _pdf_text(meaning_text, unicode_font))
            if fix_text:
                pdf.set_x(left + 3.5)
                pdf.set_text_color(*RGB["text"])
                pdf.multi_cell(usable_w - 7.0, 3.8, _pdf_text(fix_text, unicode_font))
            pdf.set_xy(left, y + card_h + 1.8)
    else:
        _pdf_ensure_space(pdf, 10.0)
        y = pdf.get_y()
        pdf.set_fill_color(*RGB["ok_bg"])
        pdf.set_draw_color(*RGB["ok_border"])
        _pdf_rounded_rect(pdf, left, y, usable_w, 9.0, style="FD", radius=2.5)
        pdf.set_xy(left + 4.0, y + 2.3)
        pdf.set_font(font_name, "B", 8.5)
        pdf.set_text_color(*RGB["ok_fg"])
        pdf.cell(usable_w - 8.0, 4.4, "No risky open ports or security advisories were detected.")
        pdf.set_xy(left, y + 11.0)

    if context["hygiene_reminders"]:
        pdf.set_font(font_name, "", 7.8)
        hyg_h = 8.0 + sum(
            _pdf_measure_lines(pdf, usable_w - 12.0, 3.8, f"* {rem}")
            for rem in context["hygiene_reminders"]
        )
        _pdf_ensure_space(pdf, hyg_h + 2.0)
        y = pdf.get_y()
        pdf.set_fill_color(*RGB["card_inset"])
        pdf.set_draw_color(*RGB["border"])
        _pdf_rounded_rect(pdf, left, y, usable_w, hyg_h, style="FD", radius=2.5)
        pdf.set_xy(left + 4.0, y + 2.2)
        pdf.set_font(font_name, "B", 8)
        pdf.set_text_color(*RGB["text"])
        pdf.cell(usable_w - 8.0, 4.0, "Baseline Security Hygiene", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_name, "", 7.8)
        pdf.set_text_color(*RGB["text_secondary"])
        for reminder in context["hygiene_reminders"]:
            pdf.set_x(left + 4.0)
            pdf.multi_cell(usable_w - 8.0, 3.8, _pdf_text(f"* {reminder}", unicode_font))
        pdf.set_xy(left, y + hyg_h + 3.5)

    # Section 6: Quick Reference Glossary (2-column grid)
    _pdf_section_heading(pdf, "Quick Reference Glossary", min_follow_mm=22.0)
    glossary_items = list(context["glossary"])
    g_gap = 3.5
    g_w = (usable_w - g_gap) / 2.0
    for idx in range(0, len(glossary_items), 2):
        pair = glossary_items[idx:idx + 2]
        pdf.set_font(font_name, "", 7.8)
        pair_h = max(
            12.0,
            max(_pdf_measure_lines(pdf, g_w - 6.0, 3.7, definition) + 8.5 for _, definition in pair),
        )
        _pdf_ensure_space(pdf, pair_h + 2.0)
        y = pdf.get_y()
        for col, (term, definition) in enumerate(pair):
            gx = left + col * (g_w + g_gap)
            pdf.set_fill_color(*RGB["card_inset"])
            pdf.set_draw_color(*RGB["border"])
            _pdf_rounded_rect(pdf, gx, y, g_w, pair_h, style="FD", radius=2.5)
            pdf.set_xy(gx + 3.0, y + 2.2)
            pdf.set_font(font_name, "B", 8)
            pdf.set_text_color(*RGB["text"])
            pdf.cell(g_w - 6.0, 4.0, _pdf_text(term, unicode_font))
            pdf.set_xy(gx + 3.0, y + 6.4)
            pdf.set_font(font_name, "", 7.8)
            pdf.set_text_color(*RGB["text_secondary"])
            pdf.multi_cell(g_w - 6.0, 3.7, _pdf_text(definition, unicode_font))
        pdf.set_xy(left, y + pair_h + 2.2)

    output = Path(output_path)
    pdf.output(str(output))
    return output


def format_support_summary(
    scan_data: dict[str, object],
    action_plan: dict[str, object],
    troubleshoot_result: dict[str, object] | None = None,
) -> str:
    """Format a copy-ready plain-text network summary for support or sharing."""
    devices = scan_data.get("devices", [])
    if not isinstance(devices, list):
        devices = []
    context = _report_context(
        devices,
        _as_dict(scan_data.get("network_info")),
        _as_dict(scan_data.get("ping_results")),
        (),
        scan_data,
        action_plan,
        troubleshoot_result,
    )
    lines = [
        "BLIP NETWORK SUPPORT SUMMARY",
        f"Generated: {context['generated_at']}",
        f"Subnet: {context['subnet']}",
        f"Health score: {context['health_score']}/100 ({context['health_label']})",
        f"Trend: {context['trend_summary']}",
        "",
        "PRIORITY ACTIONS",
    ]
    lines.extend(
        f"- {action}" for action in context["top_actions"]
    )
    if not context["top_actions"]:
        lines.append("- None identified.")
    lines.extend(["", "DEVICES"])
    for device in devices:
        # Resolve device names with the same non-"Unknown" chain used in HTML and PDF reports.
        name = resolve_device_name(device)
        average = device.get("avg_latency_ms", device.get("avg_latency", device.get("latency_ms", "—")))
        maximum = device.get("max_latency_ms", device.get("max_latency", "—"))
        loss = device.get("packet_loss_pct", device.get("packet_loss", 0))
        lines.append(
            f"- {name} | IP {device.get('ip_address', 'Unknown')} | "
            f"Avg {average} ms | Max {maximum} ms | Loss {loss}% | "
            f"Status {device.get('status', 'Unknown')}"
        )
    lines.extend(["", "SECURITY FINDINGS"])
    for finding in context["security_findings"]:
        lines.append(
            f"- [{finding.get('severity', 'Info')}] {finding.get('title', 'Finding')}: "
            f"{finding.get('explanation', '')}"
        )
        if finding.get("fix_step"):
            lines.append(f"  Suggested fix: {finding['fix_step']}")
    troubleshoot = context["troubleshoot_result"]
    if troubleshoot:
        lines.extend([
            "",
            "CONNECTION CHECK",
            str(troubleshoot.get("verdict_title", "Connection check")),
            str(troubleshoot.get("explanation", "")),
        ])
        lines.extend(
            f"- {action}" for action in troubleshoot.get("recommended_actions", [])
        )
    lines.extend(["", "GLOSSARY"])
    lines.extend(f"- {term}: {definition}" for term, definition in context["glossary"])
    return "\n".join(lines)
