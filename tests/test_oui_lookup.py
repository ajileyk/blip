import json
import sqlite3
from types import SimpleNamespace

import pytest

from blip.core import analyzer, oui_lookup, scanner
from blip.database.db_manager import DatabaseManager
from blip.gui.web_api import BlipWebApi
from tools.update_oui import clean_vendor_name


@pytest.fixture(autouse=True)
def _reset_oui_cache():
    oui_lookup.clear_oui_registry_cache()
    yield
    oui_lookup.clear_oui_registry_cache()


def _write_fake_registry(tmp_path, entries: dict[str, str], built: str = "2026-12-04") -> None:
    data_dir = tmp_path / "blip" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    payload = {"built": built, "entries": entries}
    (data_dir / "oui.json").write_text(json.dumps(payload), encoding="utf-8")


def test_multicast_and_broadcast_checked_before_randomized_bit(monkeypatch, tmp_path) -> None:
    _write_fake_registry(tmp_path, {"FFFFFF": "Should Not Match", "01005E": "Multicast Vendor"})
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    for mac in ("FF:FF:FF:FF:FF:FF", "01:00:5E:00:00:01", "33:33:00:00:00:01", "03-11-22-33-44-55"):
        info = oui_lookup.lookup_vendor_info(mac)
        assert info == {"vendor": None, "source": "multicast", "randomized": False}
        assert oui_lookup.lookup_vendor(mac) == "Unknown Vendor"


def test_locally_administered_mac_detected_as_private_wifi(monkeypatch, tmp_path) -> None:
    # Even if an entry existed in oui.json for 021122, U/L bit (0x02) must classify as private.
    _write_fake_registry(tmp_path, {"021122": "Spoofed Vendor"})
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    for mac in ("02:11:22:33:44:55", "aa-bb-cc-dd-ee-ff", "DE:AD:BE:EF:00:01"):
        info = oui_lookup.lookup_vendor_info(mac)
        assert info == {
            "vendor": "Private Wi-Fi address",
            "source": "private",
            "randomized": True,
        }
        assert oui_lookup.lookup_vendor(mac) == "Private Wi-Fi address"


def test_longest_prefix_precedence_9_over_7_over_6(monkeypatch, tmp_path) -> None:
    _write_fake_registry(
        tmp_path,
        {
            "102030": "Base MA-L",
            "1020304": "Medium MA-M",
            "102030456": "Specific MA-S",
        },
        built="2026-12-01",
    )
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    assert oui_lookup.get_oui_registry_meta() == {"built": "2026-12-01", "count": 3}
    assert oui_lookup.lookup_vendor_info("10:20:30:45:67:89") == {
        "vendor": "Specific MA-S",
        "source": "ieee",
        "randomized": False,
    }
    assert oui_lookup.lookup_vendor_info("10:20:30:4F:00:01") == {
        "vendor": "Medium MA-M",
        "source": "ieee",
        "randomized": False,
    }
    assert oui_lookup.lookup_vendor_info("10:20:30:AA:BB:CC") == {
        "vendor": "Base MA-L",
        "source": "ieee",
        "randomized": False,
    }


def test_user_override_precedence_and_unknown_vendor_handling(monkeypatch, tmp_path) -> None:
    _write_fake_registry(tmp_path, {"001122": "Original IEEE"})
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    assert oui_lookup.lookup_vendor_info("02:11:22:33:44:55", user_override="Custom NAS") == {
        "vendor": "Custom NAS",
        "source": "user",
        "randomized": False,
    }
    # Legacy "Unknown Vendor" text must not override IEEE or private classification.
    assert oui_lookup.lookup_vendor_info("00:11:22:33:44:55", user_override="Unknown Vendor") == {
        "vendor": "Original IEEE",
        "source": "ieee",
        "randomized": False,
    }
    assert oui_lookup.lookup_vendor_info("not-a-mac") == {
        "vendor": None,
        "source": "invalid",
        "randomized": False,
    }


def test_missing_registry_falls_back_safely(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    assert oui_lookup.get_oui_registry_meta() == {"built": None, "count": 0}
    assert oui_lookup.lookup_vendor_info("00:11:22:33:44:55") == {
        "vendor": None,
        "source": "unknown",
        "randomized": False,
    }
    assert oui_lookup.lookup_vendor("00:11:22:33:44:55") == "Unknown Vendor"


def test_arp_lookup_filters_multicast_and_discover_attaches_vendor_metadata(monkeypatch, tmp_path) -> None:
    _write_fake_registry(tmp_path, {"001122": "Apple"})
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    arp_output = "\n".join(
        [
            "Interface: 192.168.1.50 --- 0x7",
            "  192.168.1.1           00-11-22-33-44-55     dynamic",
            "  192.168.1.2           02-aa-bb-cc-dd-ee     dynamic",
            "  224.0.0.22            01-00-5e-00-00-16     static",
            "  192.168.1.255         ff-ff-ff-ff-ff-ff     static",
        ]
    )
    monkeypatch.setattr(
        scanner.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(stdout=arp_output, returncode=0),
    )

    parsed_arp = scanner.arp_lookup()
    assert parsed_arp == {
        "192.168.1.1": "00:11:22:33:44:55",
        "192.168.1.2": "02:AA:BB:CC:DD:EE",
    }

    monkeypatch.setattr(scanner, "_local_mac_addresses", lambda: {})
    monkeypatch.setattr(
        scanner,
        "get_local_network_info",
        lambda: scanner.NetworkInfo("192.168.1.50", "192.168.1.0/24", "Wi-Fi", "255.255.255.0"),
    )
    monkeypatch.setattr("blip.core.troubleshooter.get_default_gateway", lambda: "192.168.1.1")
    monkeypatch.setattr(scanner, "_hostname", lambda ip: f"host-{ip.split('.')[-1]}")
    monkeypatch.setattr(
        scanner,
        "ping_metrics",
        lambda ip, count=1, timeout=1.0: (
            {
                "ip_address": ip,
                "avg_latency_ms": 4.0,
                "max_latency_ms": 5.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
            }
            if ip in {"192.168.1.1", "192.168.1.2"}
            else {
                "ip_address": ip,
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100.0,
                "status": "Unreachable",
            }
        ),
    )

    devices = scanner.discover_devices("192.168.1.0/29")
    by_ip = {device["ip_address"]: device for device in devices}
    assert by_ip["192.168.1.1"]["vendor"] == "Apple"
    assert by_ip["192.168.1.1"]["vendor_source"] == "ieee"
    assert by_ip["192.168.1.1"]["randomized_mac"] is False
    assert by_ip["192.168.1.2"]["vendor"] == "Private Wi-Fi address"
    assert by_ip["192.168.1.2"]["vendor_source"] == "private"
    assert by_ip["192.168.1.2"]["randomized_mac"] is True


def test_database_vendor_override_migration_and_web_api(monkeypatch, tmp_path) -> None:
    _write_fake_registry(tmp_path, {"001122": "TP-Link"}, built="2026-12-03")
    monkeypatch.setattr(oui_lookup, "get_resource_root", lambda: tmp_path)

    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE device_profiles (
                mac_address TEXT PRIMARY KEY,
                nickname TEXT,
                vendor TEXT,
                first_seen TEXT,
                last_seen TEXT
            )
            """
        )
        conn.commit()

    db = DatabaseManager(db_path)
    db.initialize()
    with sqlite3.connect(db_path) as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(device_profiles)").fetchall()}
    assert "vendor_override" in cols

    db.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.2",
                "hostname": "nas-box",
                "mac_address": "02:11:22:33:44:55",
                "vendor": "Private Wi-Fi address",
                "avg_latency_ms": 12.0,
                "max_latency_ms": 15.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
                "open_ports": [],
            }
        ],
        scan_id="scan-1",
        health_score=95,
    )

    api = BlipWebApi(db)
    try:
        initial = api.get_initial_state()
        assert initial["oui_built"] == "2026-12-03"
        assert initial["oui_count"] == 1
        assert initial["latest_scan"]["devices"][0]["vendor_source"] == "private"
        assert initial["latest_scan"]["devices"][0]["randomized_mac"] is True

        saved = api.set_device_vendor("02-11-22-33-44-55", "Synology NAS")
        assert saved["status"] == "saved"
        assert saved["vendor"] == "Synology NAS"
        assert saved["devices"][0]["vendor"] == "Synology NAS"
        assert saved["devices"][0]["vendor_source"] == "user"
        assert saved["devices"][0]["randomized_mac"] is False

        cleared = api.set_device_vendor("02:11:22:33:44:55", "")
        assert cleared["vendor"] == ""
        assert cleared["devices"][0]["vendor"] == "Private Wi-Fi address"
        assert cleared["devices"][0]["vendor_source"] == "private"
        assert db.get_vendor_overrides() == {}
    finally:
        api.shutdown()


def test_infer_device_type_handles_hostname_vendor_and_port_hints() -> None:
    assert analyzer.infer_device_type({"hostname": "DESKTOP-WORK01"}) == "laptop"
    assert analyzer.infer_device_type({"hostname": "LAPTOP-DEV"}) == "laptop"
    assert analyzer.infer_device_type({"hostname": "Phone-1", "vendor": "Private Wi-Fi address"}) == "phone"
    assert analyzer.infer_device_type({"hostname": "ESP_44AABB"}) == "iot"
    assert analyzer.infer_device_type({"hostname": "Unnamed device", "open_ports": [62078]}) == "phone"
    assert analyzer.infer_device_type({"hostname": "Unnamed device", "open_ports": [9100]}) == "iot"
    assert analyzer.infer_device_type({"hostname": "Unnamed device", "open_ports": [554]}) == "iot"


def test_clean_vendor_name_strips_suffixes_aliases_and_all_caps() -> None:
    assert clean_vendor_name("SHENZHEN EXAMPLE TECH CO.,LTD.") == "Shenzhen Example Tech"
    assert clean_vendor_name("TP-LINK CORPORATION LIMITED") == "TP-Link"
    assert clean_vendor_name("ASUSTek COMPUTER INC.") == "ASUS"
    assert clean_vendor_name("ESPRESSIF INC.") == "Espressif"
    assert clean_vendor_name("ACME WIDGETS CORP") == "Acme Widgets"
