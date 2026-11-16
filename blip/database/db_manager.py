"""SQLite database setup and access for BLIP."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class DatabaseManager:
    """Manage the local BLIP history database."""

    def __init__(self, database_path: str | Path = "blip_history.db") -> None:
        self.database_path = Path(database_path)

    def connect(self) -> sqlite3.Connection:
        """Open a connection to the configured database."""
        return sqlite3.connect(self.database_path)

    def initialize(self) -> None:
        """Create scan and device tables when they do not exist."""
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    network TEXT
                );
                CREATE TABLE IF NOT EXISTS devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id INTEGER NOT NULL,
                    ip_address TEXT NOT NULL,
                    mac_address TEXT,
                    hostname TEXT,
                    latency_ms REAL,
                    packet_loss REAL DEFAULT 0,
                    FOREIGN KEY (scan_id) REFERENCES scans (id)
                );
                """
            )
