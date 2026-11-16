import sqlite3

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
