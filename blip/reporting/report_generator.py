"""HTML, PDF, and plain-text report generation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
import unicodedata

from fpdf import FPDF
from fpdf.enums import MethodReturnValue
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..core.analyzer import generate_action_plan
from ..core.troubleshooter import run_quick_troubleshoot


_GLOSSARY = (
    ("Latency", "How long a device takes to respond; lower is usually better."),
    ("Max Latency", "The slowest response during the test, which can reveal sudden delays."),
    ("Packet Loss", "The percentage of network checks that did not receive a response."),
    ("MAC Address", "A unique network identifier assigned to a device's network adapter."),
    ("Open Ports", "Network services on a device that are accepting connections."),
)
_READINESS_LABELS = (
    ("video_calls", "Video calls"),
    ("online_gaming", "Online gaming"),
    ("hd_streaming", "HD streaming"),
    ("web_browsing", "Web browsing"),
)


def _as_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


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
    badges = [
        {
            "label": label,
            "status": _as_dict(readiness.get(key)).get("status", "Not ready"),
        }
        for key, label in _READINESS_LABELS
    ]
    top_actions = plan.get("top_actions")
    if not isinstance(top_actions, (list, tuple)):
        top_actions = [
            item.get("fix_step")
            for item in plan.get("recommendations", [])
            if isinstance(item, dict) and item.get("severity") != "Info"
        ][:3] if isinstance(plan.get("recommendations"), list) else []

    findings: list[dict[str, object]] = []
    plan_findings = plan.get("recommendations", [])
    if isinstance(plan_findings, list):
        findings.extend(item for item in plan_findings if isinstance(item, dict))
    for recommendation in recommendations:
        if recommendation and not any(
            recommendation in str(item.get(key, ""))
            for item in findings
            for key in ("title", "explanation", "fix_step")
        ):
            findings.append({
                "severity": "Info",
                "title": "Recommendation",
                "explanation": recommendation,
                "fix_step": "",
            })

    troubleshoot = (
        troubleshoot_result
        if troubleshoot_result is not None
        else run_quick_troubleshoot()
    )
    return {
        "generated_at": datetime.now(timezone.utc).astimezone().strftime(
            "%Y-%m-%d %H:%M:%S %Z"
        ),
        "devices": device_rows,
        "network_info": network,
        "ping_results": ping_results or {},
        "scan_metadata": metadata,
        "subnet": network.get("subnet") or metadata.get("subnet") or "Unknown",
        "local_ip": network.get("ip_address") or "Unknown",
        "duration": metadata.get("duration_sec", "—"),
        "action_plan": plan,
        "health": health,
        "health_score": health.get("score", "—"),
        "health_label": health.get("label", "Not available"),
        "trend_summary": plan.get("trend_summary", "No scan-over-scan comparison available."),
        "top_actions": list(top_actions)[:3],
        "readiness_badges": badges,
        "security_findings": findings,
        "troubleshoot_result": troubleshoot,
        "glossary": _GLOSSARY,
    }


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
    """Render a complete styled diagnostic report using the bundled template."""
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


def _pdf_text(value: object) -> str:
    """Normalize text to characters supported by the built-in PDF fonts."""
    text = str(value).translate(str.maketrans({
        "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "*", "\u2026": "...",
        "\u2713": "[x]", "\u2717": "[!]", "\u00b7": "|",
    }))
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("latin-1", "replace").decode("latin-1")


def _pdf_block(pdf: FPDF, text: object, line_height: float = 5) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        0,
        line_height,
        _pdf_text(text),
        new_x="LMARGIN",
        new_y="NEXT",
    )


def _pdf_paragraph(pdf: FPDF, label: str, text: object) -> None:
    pdf.set_font("Helvetica", "B", 10)
    _pdf_block(pdf, label)
    pdf.set_font("Helvetica", size=10)
    _pdf_block(pdf, text)
    pdf.ln(1)


def _pdf_table(
    pdf: FPDF,
    headers: list[str],
    rows: list[list[object]],
    widths: list[float],
) -> None:
    line_height = 4

    def draw_row(values: list[object], bold: bool = False) -> None:
        pdf.set_font("Helvetica", "B" if bold else "", 7)
        texts = [_pdf_text(value) for value in values]
        heights = [
            pdf.multi_cell(
                width,
                line_height,
                text,
                dry_run=True,
                output=MethodReturnValue.HEIGHT,
            )
            for width, text in zip(widths, texts)
        ]
        row_height = max(heights, default=line_height)
        if pdf.get_y() + row_height > pdf.h - pdf.b_margin:
            pdf.add_page()
            draw_row(headers, bold=True)
            pdf.set_font("Helvetica", "B" if bold else "", 7)
        y = pdf.get_y()
        x = pdf.l_margin
        for width, text in zip(widths, texts):
            pdf.rect(x, y, width, row_height)
            pdf.set_xy(x + 1, y + 1)
            pdf.multi_cell(width - 2, line_height, text)
            x += width
        pdf.set_xy(pdf.l_margin, y + row_height)

    draw_row(headers, bold=True)
    for row in rows:
        draw_row(row)
    pdf.ln(2)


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
    """Create a detailed PDF report using fpdf2's built-in Helvetica font."""
    context = _report_context(
        devices,
        network_info,
        ping_results,
        recommendations,
        scan_metadata,
        action_plan,
        troubleshoot_result,
    )
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    _pdf_block(pdf, "BLIP Network Monitoring Report", 9)
    _pdf_paragraph(
        pdf,
        "Executive health",
        f"Generated: {context['generated_at']} | Subnet: {context['subnet']} | "
        f"Health score: {context['health_score']}/100 ({context['health_label']})",
    )
    _pdf_paragraph(pdf, "Scan-over-scan trend", context["trend_summary"])
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(text="Activity readiness", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    for badge in context["readiness_badges"]:
        _pdf_block(pdf, f"{badge['label']}: {badge['status']}")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 13)
    _pdf_block(pdf, "Top 3 priority actions today", 7)
    pdf.set_font("Helvetica", size=10)
    if context["top_actions"]:
        for action in context["top_actions"]:
            _pdf_block(pdf, f"[ ] {action}")
    else:
        _pdf_block(pdf, "No priority actions were identified.")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 13)
    _pdf_block(pdf, "Device and ping statistics", 7)
    device_rows: list[list[object]] = []
    for device in context["devices"]:
        device_rows.append([
            device.get("nickname") or device.get("device_name") or device.get("hostname") or "Unknown",
            f"{device.get('vendor') or 'Unknown'} / {device.get('device_role') or device.get('role') or 'Unknown'}",
            device.get("ip_address") or "Unknown",
            device.get("mac_address") or "Unknown",
            device.get("avg_latency_ms", device.get("avg_latency", device.get("latency_ms", "—"))),
            device.get("max_latency_ms", device.get("max_latency", "—")),
            device.get("packet_loss_pct", device.get("packet_loss", 0)),
            device.get("status") or "Unknown",
            "NEW" if device.get("is_new") else "",
        ])
    widths = [35, 38, 28, 38, 24, 24, 20, 28, 14]
    _pdf_table(
        pdf,
        ["Name", "Vendor / Role", "IP", "MAC", "Avg ms", "Max ms", "Loss %", "Status", "New"],
        device_rows,
        widths,
    )

    pdf.set_font("Helvetica", "B", 13)
    _pdf_block(pdf, "Security and port findings", 7)
    findings = context["security_findings"]
    if findings:
        for finding in findings:
            severity = finding.get("severity", "Info")
            title = finding.get("title", "Finding")
            explanation = finding.get("explanation", "")
            fix_step = finding.get("fix_step", "")
            _pdf_paragraph(pdf, f"{severity}: {title}", explanation)
            if fix_step:
                _pdf_paragraph(pdf, "Suggested fix", fix_step)
    else:
        _pdf_block(pdf, "No security findings were reported.")

    troubleshoot = context["troubleshoot_result"]
    if troubleshoot:
        _pdf_paragraph(
            pdf,
            troubleshoot.get("verdict_title", "Connection check"),
            troubleshoot.get("explanation", ""),
        )
        for action in troubleshoot.get("recommended_actions", []):
            _pdf_block(pdf, f"[ ] {action}")

    pdf.set_font("Helvetica", "B", 13)
    _pdf_block(pdf, "Beginner-friendly glossary", 7)
    for term, definition in context["glossary"]:
        _pdf_paragraph(pdf, term, definition)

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
        name = device.get("nickname") or device.get("device_name") or device.get("hostname") or "Unknown"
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
