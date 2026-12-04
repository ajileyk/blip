import sqlite3

import pytest

from blip.database.db_manager import DatabaseManager


def test_initialize_creates_tables(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    database.initialize()
    with sqlite3.connect(tmp_path / "history.db") as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert {"scans", "devices"} <= tables


def test_save_and_fetch_scan(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    database.save_scan(
        "192.168.1.0/24",
        [{
            "ip_address": "192.168.1.2",
            "hostname": "host",
            "mac_address": "aa:bb:cc:dd:ee:ff",
            "avg_latency_ms": 12,
            "max_latency_ms": 15,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [80],
        }],
        duration_sec=2.5,
    )
    latest = database.latest_scan()
    assert latest is not None
    assert latest["subnet"] == "192.168.1.0/24"
    assert latest["devices"][0]["open_ports"] == [80]


def test_initialize_migrates_existing_database_without_losing_rows(tmp_path) -> None:
    path = tmp_path / "history.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scan_id TEXT,
                timestamp TEXT,
                subnet TEXT,
                duration_sec REAL
            );
            CREATE TABLE devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scan_id INTEGER NOT NULL,
                ip_address TEXT NOT NULL,
                mac_address TEXT
            );
            INSERT INTO scans (scan_id, timestamp, subnet, duration_sec)
            VALUES ('old-scan', '2025-01-01T00:00:00+00:00', '192.168.1.0/24', 1);
            INSERT INTO devices (scan_id, ip_address, mac_address)
            VALUES (1, '192.168.1.2', 'aa:bb:cc:dd:ee:ff');
            """
        )

    database = DatabaseManager(path)
    database.initialize()
    database.save_scan("192.168.1.0/24", [], scan_id="new-scan")

    with sqlite3.connect(path) as connection:
        scan_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(scans)")
        }
        device_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(devices)")
        }
        old_row = connection.execute(
            "SELECT scan_id, subnet FROM scans WHERE scan_id = 'old-scan'"
        ).fetchone()
        old_device = connection.execute(
            "SELECT ip_address FROM devices WHERE scan_id = 1"
        ).fetchone()
        profile_table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='device_profiles'"
        ).fetchone()
    assert {"health_score", "avg_latency", "packet_loss"} <= scan_columns
    assert {"vendor", "device_role", "is_new"} <= device_columns
    assert profile_table == ("device_profiles",)
    assert old_row == ("old-scan", "192.168.1.0/24")
    assert old_device == ("192.168.1.2",)


def test_device_profiles_and_previous_scan_summary(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    database.save_scan(
        "192.168.1.0/24",
        [{
            "ip_address": "192.168.1.2",
            "mac_address": "AA-BB-CC-DD-EE-FF",
            "avg_latency_ms": 12,
            "packet_loss_pct": 5,
        }],
        scan_id="first",
        health_score=90,
        avg_latency=12,
        packet_loss=5,
    )
    database.set_device_nickname("AA-BB-CC-DD-EE-FF", "Living Room TV")
    database.upsert_device_profiles(
        [{
            "mac_address": "aa:bb:cc:dd:ee:ff",
            "vendor": "Example Vendor",
        }],
        "2025-01-02T00:00:00+00:00",
    )
    database.save_scan("192.168.1.0/24", [], scan_id="second")

    assert database.get_known_macs() == {"AA:BB:CC:DD:EE:FF"}
    assert database.get_nicknames() == {
        "AA:BB:CC:DD:EE:FF": "Living Room TV"
    }
    history = database.scan_history(limit=2)
    assert history[1]["devices"][0]["mac_address"] == "AA:BB:CC:DD:EE:FF"
    assert history[1]["devices"][0]["nickname"] == "Living Room TV"
    previous = database.get_previous_scan_summary(exclude_scan_id="second")
    assert previous is not None
    assert previous["scan_id"] == "first"
    assert previous["health_score"] == 90
    assert previous["avg_latency"] == 12
    assert previous["packet_loss"] == 5
    with database.connect() as connection:
        profile = connection.execute(
            "SELECT vendor, first_seen, last_seen FROM device_profiles"
        ).fetchone()
    assert profile["vendor"] == "Example Vendor"
    assert profile["first_seen"] != profile["last_seen"]


def test_nickname_mac_normalization_migration_and_validation(tmp_path) -> None:
    path = tmp_path / "legacy_profiles.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE device_profiles (
                mac_address TEXT PRIMARY KEY,
                nickname TEXT,
                vendor TEXT,
                first_seen TEXT,
                last_seen TEXT
            );
            INSERT INTO device_profiles (mac_address, nickname, vendor)
            VALUES ('aa-bb-cc-dd-ee-11', 'Router', 'ASUS'),
                   ('unknown', 'Bad Row', 'None');
            """
        )

    database = DatabaseManager(path)
    database.initialize()

    assert database.get_nicknames() == {"AA:BB:CC:DD:EE:11": "Router"}
    assert database.get_known_macs() == {"AA:BB:CC:DD:EE:11"}
    with pytest.raises(ValueError, match="MAC"):
        database.set_device_nickname("Unknown", "Invalid")


def test_clear_all_data_removes_scans_devices_profiles_and_findings(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "blip.db")
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.10",
                "hostname": "laptop",
                "mac_address": "AA:BB:CC:DD:EE:10",
                "avg_latency_ms": 18,
                "max_latency_ms": 25,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            }
        ],
        scan_id="scan-1",
        health_score=94,
        avg_latency=18.0,
    )
    database.set_device_nickname("AA:BB:CC:DD:EE:10", "Work Laptop")
    database.set_finding_expected("192.168.1.10:22", True)

    database.clear_all_data()

    assert database.scan_history() == []
    assert database.latest_scan() is None
    assert database.get_nicknames() == {}
    assert database.get_known_macs() == set()
    assert database.get_expected_findings() == []


def test_save_all_unreachable_scan_preserves_none_latencies_and_wan_updates(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "unreachable.db")
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router",
                "mac_address": "00:11:22:33:44:55",
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100,
                "status": "Unreachable",
                "open_ports": [],
            }
        ],
        scan_id="scan-down",
        health_score=0,
        avg_latency=None,
        packet_loss=100.0,
        wan_reachable=False,
        dns_resolved=False,
        fault_layer="isp",
    )

    latest = database.latest_scan()
    assert latest is not None
    assert latest["health_score"] == 0
    assert latest["avg_latency"] is None
    assert latest["packet_loss"] == 100.0
    assert latest["wan_reachable"] == 0
    assert latest["dns_resolved"] == 0
    assert latest["fault_layer"] == "isp"
    assert latest["devices"][0]["avg_latency"] is None
    assert latest["devices"][0]["max_latency"] is None

    assert database.update_scan_ground_truth(
        "scan-down",
        health_score=98,
        wan_reachable=True,
        dns_resolved=True,
        fault_layer="none",
    )
    updated = database.latest_scan()
    assert updated is not None
    assert updated["health_score"] == 98
    assert updated["wan_reachable"] == 1
    assert updated["dns_resolved"] == 1
    assert updated["fault_layer"] == "none"
