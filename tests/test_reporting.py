from blip.core.analyzer import generate_action_plan
from blip.reporting.report_generator import (
    format_support_summary,
    generate_html_report,
    generate_pdf_report,
)


def _sample_devices(nickname: str = "Living Room TV") -> list[dict[str, object]]:
    return [
        {
            "nickname": nickname,
            "hostname": "tv.local",
            "vendor": "Example Vendor",
            "device_role": "Media device",
            "ip_address": "192.168.1.15",
            "mac_address": "00:11:22:33:44:55",
            "avg_latency_ms": 24,
            "max_latency_ms": 39,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [23],
            "is_new": True,
        }
    ]


def test_html_report_contains_latency_actions_and_glossary(tmp_path) -> None:
    devices = _sample_devices()
    output = tmp_path / "network-report.html"
    generate_html_report(
        devices,
        output,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        scan_metadata={"duration_sec": 1.5},
        action_plan=generate_action_plan(devices),
        troubleshoot_result={},
    )

    html = output.read_text(encoding="utf-8")

    assert "Max Latency" in html
    assert "top 3" in html.lower() and "actions" in html.lower()
    assert "glossary" in html.lower()
    assert "Telnet" in html


def test_pdf_report_is_valid_with_non_latin_nickname(tmp_path) -> None:
    devices = _sample_devices("テレビ📺")
    output = tmp_path / "network-report.pdf"
    generate_pdf_report(
        devices,
        output,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        action_plan=generate_action_plan(devices),
        troubleshoot_result={},
    )

    pdf = output.read_bytes()

    assert output.stat().st_size > 0
    assert pdf.startswith(b"%PDF-")


def test_format_support_summary_includes_report_sections() -> None:
    devices = _sample_devices()
    action_plan = generate_action_plan(devices)
    summary = format_support_summary(
        {
            "devices": devices,
            "network_info": {
                "ip_address": "192.168.1.10",
                "subnet": "192.168.1.0/24",
            },
        },
        action_plan,
        troubleshoot_result={},
    )

    assert "BLIP NETWORK SUPPORT SUMMARY" in summary
    assert "PRIORITY ACTIONS" in summary
    assert "Max 39 ms" in summary
    assert "GLOSSARY" in summary
