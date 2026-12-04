from datetime import datetime

from blip.core.analyzer import generate_action_plan
from blip.reporting.report_generator import (
    default_report_filename,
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


def _sample_troubleshoot() -> dict[str, object]:
    return {
        "verdict_title": "Your connection looks healthy",
        "explanation": "The local adapter, gateway, internet probe, and DNS check all responded.",
        "recommended_actions": ["No action is needed."],
        "hops": {
            "adapter": {"connected": True, "interface": "Wi-Fi", "ip_address": "192.168.1.10"},
            "gateway": {"ip_address": "192.168.1.1", "reachable": True, "avg_latency_ms": 4.2},
            "internet": {"ip_address": "1.1.1.1", "reachable": True, "avg_latency_ms": 18.5},
            "dns": {"hostname": "google.com", "resolved": True, "ip_address": "142.250.1.1"},
        },
    }


def test_html_report_contains_latency_actions_and_glossary(tmp_path) -> None:
    devices = _sample_devices() + [
        {
            "hostname": "offline-printer.local",
            "vendor": "Printer Co",
            "device_role": "Printer",
            "ip_address": "192.168.1.44",
            "mac_address": "aa:bb:cc:dd:ee:01",
            "avg_latency_ms": None,
            "max_latency_ms": None,
            "packet_loss_pct": 100,
            "status": "Unreachable",
            "open_ports": [],
            "is_new": False,
        }
    ]
    output = tmp_path / "network-report.html"
    generate_html_report(
        devices,
        output,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        scan_metadata={"duration_sec": 1.5},
        action_plan=generate_action_plan(devices),
        troubleshoot_result=_sample_troubleshoot(),
    )

    html = output.read_text(encoding="utf-8")

    assert "BLIP Network Report" in html
    assert "Local IP: 192.168.1.10" in html
    assert "Subnet: 192.168.1.0/24" in html
    assert "Max Latency" in html
    assert "priority actions" in html.lower()
    assert "Speed" in html
    assert "Stability" in html
    assert "Packet loss" in html
    assert "Device health" in html
    assert "Security" in html
    assert "Connection Check" in html
    assert "glossary" in html.lower()
    assert "Telnet" in html
    assert "What this means" in html
    assert "How to fix it" in html
    assert "border-l-4" not in html
    assert "http://" not in html and "https://" not in html


def test_pdf_report_is_valid_with_non_latin_nickname(tmp_path) -> None:
    devices = _sample_devices("テレビ📺")
    for idx in range(2, 22):
        devices.append(
            {
                "nickname": f"Device — {idx}’s Node…",
                "hostname": f"host-{idx}.local",
                "vendor": "LAN Vendor",
                "device_role": "Workstation" if idx % 2 else "Smart device",
                "ip_address": f"192.168.1.{100 + idx}",
                "mac_address": f"00:11:22:33:44:{idx:02x}",
                "avg_latency_ms": None if idx == 21 else 15 + idx * 2,
                "max_latency_ms": None if idx == 21 else 25 + idx * 4,
                "packet_loss_pct": 100 if idx == 21 else (2 if idx % 7 == 0 else 0),
                "status": "Unreachable" if idx == 21 else ("Slow" if idx % 7 == 0 else "Healthy"),
                "open_ports": [22, 445] if idx == 3 else ([80] if idx == 4 else []),
                "is_new": idx in {2, 5},
            }
        )

    output = tmp_path / "network-report.pdf"
    generate_pdf_report(
        devices,
        output,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        scan_metadata={"duration_sec": 3.2},
        action_plan=generate_action_plan(devices),
        troubleshoot_result=_sample_troubleshoot(),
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


def test_format_support_summary_avoids_unknown_device_name() -> None:
    devices = [
        {
            "hostname": "Unknown",
            "vendor": "Unknown Vendor",
            "ip_address": "",
            "avg_latency_ms": 20,
            "max_latency_ms": 25,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
        }
    ]
    summary = format_support_summary({"devices": devices}, generate_action_plan(devices), {})
    assert "- Unnamed device |" in summary


def test_default_report_filename_includes_date_and_time() -> None:
    moment = datetime(2026, 12, 3, 1, 57, 24)
    assert default_report_filename("pdf", moment) == "blip_report_2026-12-03_01-57-24.pdf"
    assert default_report_filename("HTML", moment) == "blip_report_2026-12-03_01-57-24.html"


def test_all_unreachable_report_renders_dash_never_zero_ms(tmp_path) -> None:
    devices = [
        {
            "hostname": "router.local",
            "ip_address": "192.168.1.1",
            "mac_address": "00:11:22:33:44:55",
            "avg_latency_ms": None,
            "max_latency_ms": None,
            "packet_loss_pct": 100,
            "status": "Unreachable",
            "open_ports": [],
        }
    ]
    plan = generate_action_plan(devices)
    html_out = tmp_path / "unreachable.html"
    pdf_out = tmp_path / "unreachable.pdf"

    generate_html_report(
        devices,
        html_out,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        action_plan=plan,
        troubleshoot_result={},
    )
    generate_pdf_report(
        devices,
        pdf_out,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        action_plan=plan,
        troubleshoot_result={},
    )
    summary = format_support_summary({"devices": devices}, plan, {})

    html_text = html_out.read_text(encoding="utf-8")
    assert "Poor" in html_text
    assert "Avg 0 ms" not in html_text
    assert "0 ms" not in summary.split("GLOSSARY")[0]
    assert "Health score: 0/100 (Poor)" in summary
    assert "Avg — | Max — | Loss 100%" in summary
    assert pdf_out.read_bytes().startswith(b"%PDF-")


def test_lan_ok_wan_down_report_shows_capped_fair_score_and_not_ready(tmp_path) -> None:
    devices = [
        {
            "hostname": "router.local",
            "device_role": "Main Router",
            "ip_address": "192.168.1.1",
            "mac_address": "00:11:22:33:44:55",
            "avg_latency_ms": 2,
            "max_latency_ms": 4,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
        }
    ]
    wan_down = {"internet_reachable": False, "dns_resolved": False, "fault_layer": "isp"}
    plan = generate_action_plan(devices, wan_status=wan_down)
    html_out = tmp_path / "wan-down.html"
    pdf_out = tmp_path / "wan-down.pdf"

    generate_html_report(
        devices,
        html_out,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        action_plan=plan,
        troubleshoot_result={},
    )
    generate_pdf_report(
        devices,
        pdf_out,
        network_info={"ip_address": "192.168.1.10", "subnet": "192.168.1.0/24"},
        action_plan=plan,
        troubleshoot_result={},
    )
    summary = format_support_summary({"devices": devices}, plan, {})

    assert plan["health"]["score"] <= 55
    assert plan["health"]["label"] == "Fair"
    html_text = html_out.read_text(encoding="utf-8")
    assert "Not ready" in html_text
    assert "No internet connection detected" in html_text
    assert "Your router responded, but no internet connection was detected." in html_text
    assert f"Health score: {plan['health']['score']}/100 (Fair)" in summary
    assert pdf_out.read_bytes().startswith(b"%PDF-")
