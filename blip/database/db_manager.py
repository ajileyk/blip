"""SQLite persistence for BLIP scan sessions and device results."""

from __future__ import annotations

from contextlib import contextmanager
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator


_MAC_RE = re.compile(r"^[0-9A-F]{2}(?::[0-9A-F]{2}){5}$")


class DatabaseManager:
    """Manage the local BLIP history database."""

    def __init__(self, database_path: str | Path = "blip_history.db") -> None:
        self.database_path = Path(database_path)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the current schema, including upgrades from the starter schema."""
        with self._session() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id TEXT,
                    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    subnet TEXT,
                    duration_sec REAL DEFAULT 0,
                    started_at TEXT,
                    network TEXT,
                    health_score INTEGER,
                    avg_latency REAL,
                    packet_loss REAL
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
                    vendor TEXT,
                    device_role TEXT,
                    is_new INTEGER DEFAULT 0,
                    FOREIGN KEY (scan_id) REFERENCES scans (id)
                );
                CREATE TABLE IF NOT EXISTS device_profiles (
                    mac_address TEXT PRIMARY KEY,
                    nickname TEXT,
                    vendor TEXT,
                    first_seen TEXT,
                    last_seen TEXT
                );
                CREATE TABLE IF NOT EXISTS expected_findings (
                    finding_key TEXT PRIMARY KEY,
                    created_at TEXT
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
                "started_at": "TEXT",
                "network": "TEXT",
                "health_score": "INTEGER",
                "avg_latency": "REAL",
                "packet_loss": "REAL",
            },
            "devices": {
                "hostname": "TEXT DEFAULT 'Unknown'",
                "mac_address": "TEXT DEFAULT 'Unknown'",
                "avg_latency": "REAL",
                "max_latency": "REAL",
                "packet_loss": "REAL DEFAULT 0",
                "status": "TEXT DEFAULT 'Unreachable'",
                "open_ports": "TEXT DEFAULT '[]'",
                "latency_ms": "REAL",
                "vendor": "TEXT",
                "device_role": "TEXT",
                "is_new": "INTEGER DEFAULT 0",
            },
        }
        # Inspect existing columns via PRAGMA table_info so schema upgrades keep historical DB rows intact.
        for table, additions in columns.items():
            existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            for name, definition in additions.items():
                if name not in existing:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        # Older DBs stored hyphenated/lowercase MACs or "unknown"; normalize keys and merge duplicates.
        profile_rows = connection.execute(
            "SELECT mac_address, nickname, vendor, first_seen, last_seen FROM device_profiles"
        ).fetchall()
        for row in profile_rows:
            raw_mac = str(row["mac_address"] or "")
            normalized = DatabaseManager.normalize_mac(raw_mac)
            if not normalized:
                connection.execute(
                    "DELETE FROM device_profiles WHERE mac_address = ?",
                    (raw_mac,),
                )
            elif normalized != raw_mac:
                connection.execute(
                    "DELETE FROM device_profiles WHERE mac_address = ?",
                    (raw_mac,),
                )
                connection.execute(
                    """
                    INSERT INTO device_profiles (mac_address, nickname, vendor, first_seen, last_seen)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(mac_address) DO UPDATE SET
                        nickname = COALESCE(NULLIF(device_profiles.nickname, ''), excluded.nickname),
                        vendor = COALESCE(NULLIF(device_profiles.vendor, ''), excluded.vendor),
                        first_seen = COALESCE(device_profiles.first_seen, excluded.first_seen),
                        last_seen = COALESCE(device_profiles.last_seen, excluded.last_seen)
                    """,
                    (
                        normalized,
                        row["nickname"],
                        row["vendor"],
                        row["first_seen"],
                        row["last_seen"],
                    ),
                )

    def save_scan(
        self,
        subnet: str,
        devices: Iterable[dict[str, object]],
        duration_sec: float = 0,
        scan_id: str | None = None,
        health_score: int | None = None,
        avg_latency: float | None = None,
        packet_loss: float | None = None,
    ) -> int:
        """Persist a scan session and its device rows, returning the SQLite ID."""
        self.initialize()
        identifier = scan_id or datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._session() as connection:
            cursor = connection.execute(
                "INSERT INTO scans "
                "(scan_id, timestamp, subnet, duration_sec, started_at, network, "
                "health_score, avg_latency, packet_loss) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    identifier,
                    timestamp,
                    subnet,
                    duration_sec,
                    timestamp,
                    subnet,
                    health_score,
                    avg_latency,
                    packet_loss,
                ),
            )
            row_id = int(cursor.lastrowid)
            for device in devices:
                raw_mac = str(device.get("mac_address") or "")
                normalized_mac = self.normalize_mac(raw_mac) or (raw_mac.strip() or "Unknown")
                connection.execute(
                    """
                    INSERT INTO devices
                    (scan_id, ip_address, hostname, mac_address, avg_latency, max_latency,
                     packet_loss, status, open_ports, latency_ms, vendor, device_role, is_new)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row_id,
                        str(device.get("ip_address", "")),
                        str(device.get("hostname", "Unknown")),
                        normalized_mac,
                        device.get("avg_latency_ms", device.get("latency_ms")),
                        device.get("max_latency_ms"),
                        device.get("packet_loss_pct", device.get("packet_loss", 0)),
                        str(device.get("status", "Unreachable")),
                        json.dumps(device.get("open_ports", [])),
                        device.get("latency_ms", device.get("avg_latency_ms")),
                        str(device.get("vendor") or "Unknown Vendor"),
                        str(device.get("device_role") or "Local Device"),
                        int(bool(device.get("is_new", False))),
                    ),
                )
            return row_id

    def latest_scan(self) -> dict[str, object] | None:
        """Return the latest session with its device rows."""
        history = self.scan_history(limit=1)
        return history[0] if history else None

    def _hydrate_scan_rows(
        self,
        connection: sqlite3.Connection,
        scans: list[sqlite3.Row],
    ) -> list[dict[str, object]]:
        if not scans:
            return []
        nickname_rows = connection.execute(
            "SELECT mac_address, nickname FROM device_profiles "
            "WHERE nickname IS NOT NULL AND nickname != ''"
        ).fetchall()
        nicknames = {
            norm: str(row["nickname"])
            for row in nickname_rows
            if (norm := self.normalize_mac(row["mac_address"]))
        }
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
                norm_mac = self.normalize_mac(row.get("mac_address"))
                if norm_mac:
                    row["mac_address"] = norm_mac
                    row["nickname"] = nicknames.get(norm_mac, "")
                else:
                    row["nickname"] = ""
            item = dict(scan)
            item["devices"] = rows
            result.append(item)
        return result

    def scan_history(self, limit: int = 20) -> list[dict[str, object]]:
        """Return recent sessions and their devices for the GUI and reports."""
        self.initialize()
        with self._session() as connection:
            scans = connection.execute(
                "SELECT * FROM scans ORDER BY COALESCE(timestamp, started_at) DESC, id DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
            return self._hydrate_scan_rows(connection, scans)

    def get_scan_by_id(self, scan_id: str | int) -> dict[str, object] | None:
        """Return a specific scan session and its hydrated devices by scan_id or row id."""
        self.initialize()
        identifier = str(scan_id or "").strip()
        if not identifier:
            return None
        with self._session() as connection:
            row = connection.execute(
                "SELECT * FROM scans WHERE scan_id = ? ORDER BY id DESC LIMIT 1",
                (identifier,),
            ).fetchone()
            if row is None and identifier.isdigit():
                row = connection.execute(
                    "SELECT * FROM scans WHERE id = ? LIMIT 1",
                    (int(identifier),),
                ).fetchone()
            if row is None:
                return None
            hydrated = self._hydrate_scan_rows(connection, [row])
            return hydrated[0] if hydrated else None

    def get_known_macs(self) -> set[str]:
        """Return MAC addresses with a persisted device profile."""
        self.initialize()
        with self._session() as connection:
            rows = connection.execute(
                "SELECT mac_address FROM device_profiles"
            ).fetchall()
            return {
                norm
                for row in rows
                if (norm := self.normalize_mac(row["mac_address"]))
            }

    def get_nicknames(self) -> dict[str, str]:
        """Return saved non-empty nicknames keyed by normalized uppercase MAC address."""
        self.initialize()
        with self._session() as connection:
            rows = connection.execute(
                "SELECT mac_address, nickname FROM device_profiles "
                "WHERE nickname IS NOT NULL AND nickname != ''"
            ).fetchall()
            return {
                norm: str(row["nickname"])
                for row in rows
                if (norm := self.normalize_mac(row["mac_address"]))
            }

    def set_device_nickname(self, mac_address: str, nickname: str) -> None:
        """Create or update a device profile nickname."""
        self.initialize()
        mac = self.normalize_mac(mac_address)
        if not mac:
            raise ValueError("A valid MAC address is required to save a device name.")
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._session() as connection:
            connection.execute(
                """
                INSERT INTO device_profiles (mac_address, nickname, first_seen, last_seen)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(mac_address) DO UPDATE SET
                    nickname = excluded.nickname,
                    last_seen = excluded.last_seen
                """,
                (mac, nickname.strip(), timestamp, timestamp),
            )

    def upsert_device_profiles(
        self, devices: list[dict[str, object]], timestamp: str
    ) -> None:
        """Update first/last-seen profiles while preserving saved nicknames."""
        self.initialize()
        with self._session() as connection:
            for device in devices:
                mac = self.normalize_mac(device.get("mac_address"))
                if not mac:
                    continue
                raw_vendor = device.get("vendor")
                vendor = str(raw_vendor) if raw_vendor else None
                connection.execute(
                    """
                    INSERT INTO device_profiles
                    (mac_address, vendor, first_seen, last_seen)
                    VALUES (?, ?, ?, ?)
                    -- Preserve saved user nicknames and known vendors across rescans.
                    ON CONFLICT(mac_address) DO UPDATE SET
                    vendor = CASE
                        WHEN excluded.vendor IS NOT NULL
                            AND excluded.vendor != 'Unknown Vendor'
                        THEN excluded.vendor
                        ELSE device_profiles.vendor
                    END,
                    last_seen = excluded.last_seen
                    """,
                    (mac, vendor, timestamp, timestamp),
                )

    def get_previous_scan_summary(
        self, exclude_scan_id: str | None = None
    ) -> dict[str, object] | None:
        """Return aggregate metrics for the most recent eligible scan."""
        self.initialize()
        query = """
            SELECT s.scan_id, s.timestamp, s.subnet, s.health_score,
                   COALESCE(s.avg_latency, AVG(d.avg_latency)) AS avg_latency,
                   MAX(COALESCE(d.max_latency, d.avg_latency)) AS max_latency,
                   COALESCE(s.packet_loss, AVG(d.packet_loss)) AS packet_loss,
                   COUNT(d.id) AS device_count
            FROM scans AS s
            LEFT JOIN devices AS d ON d.scan_id = s.id
        """
        parameters: tuple[str, ...] = ()
        if exclude_scan_id is not None:
            query += " WHERE s.scan_id IS NULL OR s.scan_id != ?"
            parameters = (exclude_scan_id,)
        query += """
            GROUP BY s.id
            ORDER BY COALESCE(s.timestamp, s.started_at) DESC, s.id DESC
            LIMIT 1
        """
        with self._session() as connection:
            row = connection.execute(query, parameters).fetchone()
            return dict(row) if row is not None else None

    def get_previous_scan_for(
        self, scan: dict[str, object]
    ) -> dict[str, object] | None:
        """Return aggregate metrics for the scan chronologically prior to *scan*."""
        self.initialize()
        stamp = str(scan.get("timestamp") or scan.get("started_at") or "")
        row_id = int(scan.get("id") or 0)
        if not stamp and row_id <= 0:
            exclude_id = (
                str(scan["scan_id"]) if scan.get("scan_id") is not None else None
            )
            return self.get_previous_scan_summary(exclude_scan_id=exclude_id)
        query = """
            SELECT s.scan_id, s.timestamp, s.subnet, s.health_score,
                   COALESCE(s.avg_latency, AVG(d.avg_latency)) AS avg_latency,
                   MAX(COALESCE(d.max_latency, d.avg_latency)) AS max_latency,
                   COALESCE(s.packet_loss, AVG(d.packet_loss)) AS packet_loss,
                   COUNT(d.id) AS device_count
            FROM scans AS s
            LEFT JOIN devices AS d ON d.scan_id = s.id
            WHERE (
                COALESCE(s.timestamp, s.started_at, '') < ?
                OR (COALESCE(s.timestamp, s.started_at, '') = ? AND s.id < ?)
            )
            GROUP BY s.id
            ORDER BY COALESCE(s.timestamp, s.started_at, '') DESC, s.id DESC
            LIMIT 1
        """
        with self._session() as connection:
            row = connection.execute(query, (stamp, stamp, row_id)).fetchone()
            return dict(row) if row is not None else None

    def get_expected_findings(self) -> list[str]:
        """Return finding keys explicitly marked as expected by the user."""
        self.initialize()
        with self._session() as connection:
            rows = connection.execute(
                "SELECT finding_key FROM expected_findings ORDER BY finding_key"
            ).fetchall()
            return [str(row["finding_key"]) for row in rows if row["finding_key"]]

    def set_finding_expected(self, finding_key: str, expected: bool = True) -> list[str]:
        """Mark or unmark a security finding key as expected in SQLite."""
        cleaned = str(finding_key or "").strip()
        if not cleaned:
            raise ValueError("Finding key must not be empty.")
        self.initialize()
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._session() as connection:
            if expected:
                connection.execute(
                    """
                    INSERT INTO expected_findings (finding_key, created_at)
                    VALUES (?, ?)
                    ON CONFLICT(finding_key) DO UPDATE SET
                    created_at = excluded.created_at
                    """,
                    (cleaned, timestamp),
                )
            else:
                connection.execute(
                    "DELETE FROM expected_findings WHERE finding_key = ?",
                    (cleaned,),
                )
        return self.get_expected_findings()

    def clear_all_data(self) -> None:
        """Delete all saved scans, devices, nicknames, and expected findings."""
        self.initialize()
        # Delete child rows before parent scans inside one transaction so resets leave no orphans.
        with self._session() as connection:
            connection.execute("DELETE FROM devices")
            connection.execute("DELETE FROM scans")
            connection.execute("DELETE FROM device_profiles")
            connection.execute("DELETE FROM expected_findings")

    @staticmethod
    def normalize_mac(mac_address: object) -> str:
        """Normalize a MAC address to uppercase colon format (AA:BB:CC:DD:EE:FF)."""
        if mac_address is None:
            return ""
        candidate = str(mac_address).strip().upper().replace("-", ":")
        if _MAC_RE.fullmatch(candidate) is None:
            return ""
        return candidate

    @classmethod
    def is_valid_mac(cls, mac_address: object) -> bool:
        return bool(cls.normalize_mac(mac_address))

    @classmethod
    def _normalize_mac(cls, mac_address: str) -> str:
        return cls.normalize_mac(mac_address)
