"""SQLite persistence for BLIP scan sessions and device results."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


class DatabaseManager:
    """Manage the local BLIP history database."""

    def __init__(self, database_path: str | Path = "blip_history.db") -> None:
        self.database_path = Path(database_path)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        """Create the current schema, including upgrades from the starter schema."""
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id TEXT,
                    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    subnet TEXT,
                    duration_sec REAL DEFAULT 0,
                    started_at TEXT,
                    network TEXT
                );
                CREATE TABLE IF NOT EXISTS devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id INTEGER NOT NULL,
                    ip_address TEXT NOT NULL,
                    hostname TEXT DEFAULT 'Unknown',
                    mac_address TEXT DEFAULT 'Unknown',
                    avg_latency REAL,
                    max_latency REAL,
                    packet_loss REAL DEFAULT 0,
                    status TEXT DEFAULT 'Unreachable',
                    open_ports TEXT DEFAULT '[]',
                    latency_ms REAL,
                    FOREIGN KEY (scan_id) REFERENCES scans (id)
                );
                """
            )
            self._add_missing_columns(connection)

    @staticmethod
    def _add_missing_columns(connection: sqlite3.Connection) -> None:
        columns = {
            "scans": {
                "scan_id": "TEXT",
                "timestamp": "TEXT",
                "subnet": "TEXT",
                "duration_sec": "REAL DEFAULT 0",
            },
            "devices": {
                "hostname": "TEXT DEFAULT 'Unknown'",
                "avg_latency": "REAL",
                "max_latency": "REAL",
                "status": "TEXT DEFAULT 'Unreachable'",
                "open_ports": "TEXT DEFAULT '[]'",
            },
        }
        for table, additions in columns.items():
            existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            for name, definition in additions.items():
                if name not in existing:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def save_scan(
        self,
        subnet: str,
        devices: Iterable[dict[str, object]],
        duration_sec: float = 0,
        scan_id: str | None = None,
    ) -> int:
        """Persist a scan session and its device rows, returning the SQLite ID."""
        self.initialize()
        identifier = scan_id or datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        timestamp = datetime.now(timezone.utc).isoformat()
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO scans (scan_id, timestamp, subnet, duration_sec, started_at, network) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (identifier, timestamp, subnet, duration_sec, timestamp, subnet),
            )
            row_id = int(cursor.lastrowid)
            for device in devices:
                connection.execute(
                    """
                    INSERT INTO devices
                    (scan_id, ip_address, hostname, mac_address, avg_latency, max_latency,
                     packet_loss, status, open_ports, latency_ms)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row_id,
                        str(device.get("ip_address", "")),
                        str(device.get("hostname", "Unknown")),
                        str(device.get("mac_address", "Unknown")),
                        device.get("avg_latency_ms", device.get("latency_ms")),
                        device.get("max_latency_ms"),
                        device.get("packet_loss_pct", device.get("packet_loss", 0)),
                        str(device.get("status", "Unreachable")),
                        json.dumps(device.get("open_ports", [])),
                        device.get("latency_ms", device.get("avg_latency_ms")),
                    ),
                )
            return row_id

    def latest_scan(self) -> dict[str, object] | None:
        """Return the latest session with its device rows."""
        history = self.scan_history(limit=1)
        return history[0] if history else None

    def scan_history(self, limit: int = 20) -> list[dict[str, object]]:
        """Return recent sessions and their devices for the GUI and reports."""
        self.initialize()
        with self.connect() as connection:
            scans = connection.execute(
                "SELECT * FROM scans ORDER BY COALESCE(timestamp, started_at) DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
            result = []
            for scan in scans:
                devices = connection.execute(
                    "SELECT * FROM devices WHERE scan_id = ? ORDER BY ip_address",
                    (scan["id"],),
                ).fetchall()
                rows = [dict(device) for device in devices]
                for row in rows:
                    try:
                        row["open_ports"] = json.loads(row.get("open_ports") or "[]")
                    except json.JSONDecodeError:
                        row["open_ports"] = []
                item = dict(scan)
                item["devices"] = rows
                result.append(item)
            return result
