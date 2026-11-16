"""HTML and optional PDF report generation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from jinja2 import Environment, FileSystemLoader, select_autoescape


def generate_html_report(
    devices: Iterable[dict[str, object]],
    output_path: str | Path = "blip_report.html",
    network_info: dict[str, object] | None = None,
    ping_results: dict[str, object] | None = None,
    recommendations: Iterable[str] = (),
    scan_metadata: dict[str, object] | None = None,
) -> Path:
    """Render a complete styled diagnostic report using the bundled template."""
    template_dir = Path(__file__).parents[2] / "templates"
    environment = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = environment.get_template("report_template.html")
    output = Path(output_path)
    output.write_text(
        template.render(
            generated_at=datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
            devices=list(devices),
            network_info=network_info or {},
            ping_results=ping_results or {},
            recommendations=list(recommendations),
            scan_metadata=scan_metadata or {},
        ),
        encoding="utf-8",
    )
    return output


def generate_pdf_report(
    devices: Iterable[dict[str, object]], output_path: str | Path = "blip_report.pdf"
) -> Path:
    """Create a compact PDF report when optional fpdf2 is installed."""
    from fpdf import FPDF

    output = Path(output_path)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="BLIP Diagnostic Report", new_x="LMARGIN", new_y="NEXT")
    for device in devices:
        pdf.cell(
            text=f"{device.get('ip_address', '')} - {device.get('status', 'Unknown')}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.output(str(output))
    return output
