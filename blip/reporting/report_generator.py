"""HTML and PDF report generation."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from jinja2 import Environment, FileSystemLoader


def generate_html_report(
    devices: Iterable[dict[str, object]], output_path: str | Path = "blip_report.html"
) -> Path:
    """Render a device report using the bundled Jinja2 template."""
    template_dir = Path(__file__).parents[2] / "templates"
    template = Environment(loader=FileSystemLoader(template_dir)).get_template(
        "report_template.html"
    )
    output = Path(output_path)
    output.write_text(template.render(devices=list(devices)), encoding="utf-8")
    return output


def generate_pdf_report(
    devices: Iterable[dict[str, object]], output_path: str | Path = "blip_report.pdf"
) -> Path:
    """Create a basic PDF report from device records."""
    from fpdf import FPDF

    output = Path(output_path)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="BLIP Diagnostic Report", new_x="LMARGIN", new_y="NEXT")
    for device in devices:
        pdf.cell(text=str(device), new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(output))
    return output
