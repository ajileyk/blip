"""JSON-safe bridge between the BLIP web interface and Python services."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from datetime import datetime, timezone
import ipaddress
import json
import logging
import math
import os
import re
import sqlite3
import subprocess
import threading
import time

from blip.core.analyzer import (
    calculate_statistics,
    classify_status,
    flag_new_devices,
    generate_action_plan,
)
from blip.core.scanner import (
    discover_devices,
    get_local_network_info,
    ping_metrics,
    scan_ports,
)
from blip.core.troubleshooter import run_quick_troubleshoot
from blip.database.db_manager import DatabaseManager
from blip.gui.copy import BUTTONS, HELP_ITEMS, HELP_MODAL_INTRO, HELP_MODAL_TITLE, TECHNICAL_HELP
from blip.reporting.report_generator import (
    format_support_summary,
    generate_html_report,
    generate_pdf_report,
)

logger = logging.getLogger(__name__)

_HIGH_RISK_PORTS = {21, 23, 445, 3306, 3389, 5900}


def _risky_port_count(devices: list[dict[str, object]]) -> int:
    count = 0
    for device in devices:
        for port in device.get("open_ports") or []:
            try:
                count += int(port) in _HIGH_RISK_PORTS
            except (TypeError, ValueError):
                continue
    return count


def _number(value: object) -> float | None:
    try:
        result = float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
    return result if result is not None and math.isfinite(result) else None


def _metric_value(result: object, *keys: str) -> float | None:
    for key in keys:
        value = (
            result.get(key)
            if isinstance(result, Mapping)
            else getattr(result, key, None)
        )
        parsed = _number(value)
        if parsed is not None:
            return parsed
    return None


def _device_values(
    devices: list[dict[str, object]],
    *keys: str,
) -> list[float]:
    values = []
    for device in devices:
        value = next(
            (
                number
                for key in keys
                if (number := _number(device.get(key))) is not None
            ),
            None,
        )
        if value is not None:
            values.append(value)
    return values


def compute_radar_axes(devices: list[dict[str, object]]) -> dict[str, int]:
    """Return normalized 0–100 scores for the five UI radar axes."""
    latencies = _device_values(
        devices, "avg_latency_ms", "avg_latency", "latency_ms"
    )
    maximums = _device_values(devices, "max_latency_ms", "max_latency")
    losses = _device_values(devices, "packet_loss_pct", "packet_loss")

    average_latency = sum(latencies) / len(latencies) if latencies else None
    average_loss = sum(losses) / len(losses) if losses else 0.0
    average_maximum = sum(maximums) / len(maximums) if maximums else average_latency
    if average_latency is None:
        speed = 0 if devices else 100
        stability = 0 if devices else 100
    else:
        speed = round(max(0.0, 100.0 - min(100.0, average_latency) * 0.8))
        jitter = max(0.0, (average_maximum or average_latency) - average_latency)
        stability = round(max(0.0, 100.0 - min(100.0, jitter * 2)))

    reachable = sum(
        1
        for device in devices
        if str(device.get("status", "")).lower() != "unreachable"
        and (_number(device.get("packet_loss_pct", device.get("packet_loss"))) or 0) < 100
    )
    health = round(reachable / len(devices) * 100) if devices else 100
    risky_ports = _risky_port_count(devices)
    return {
        "speed": speed,
        "stability": stability,
        "packet_loss": round(max(0.0, 100.0 - min(100.0, max(0.0, average_loss)))),
        "device_health": health,
        "security": max(0, 100 - risky_ports * 25),
    }


def build_insights(devices: list[dict[str, object]]) -> list[str]:
    """Create concise, rule-based observations from scan measurements."""
    if not devices:
        return ["Run a network scan to see devices and connection insights."]

    insights: list[str] = []
    latency_values = _device_values(
        devices, "avg_latency_ms", "avg_latency", "latency_ms"
    )
    loss_values = _device_values(devices, "packet_loss_pct", "packet_loss")
    if latency_values:
        average_latency = sum(latency_values) / len(latency_values)
        if average_latency >= 100:
            insights.append(
                f"Average response time is elevated at {average_latency:.0f} ms."
            )
        elif average_latency <= 50:
            insights.append("Devices are responding quickly, averaging under 50 ms.")
    if loss_values and max(loss_values) > 0:
        insights.append(
            f"Packet loss was detected, reaching {max(loss_values):.1f}%."
        )
    unreachable = sum(
        str(device.get("status", "")).lower() == "unreachable"
        or (_number(device.get("packet_loss_pct", device.get("packet_loss"))) or 0) >= 100
        for device in devices
    )
    if unreachable:
        insights.append(f"{unreachable} device(s) did not respond.")
    new_devices = sum(bool(device.get("is_new")) for device in devices)
    if new_devices:
        insights.append(f"Review {new_devices} new device(s) on your network.")
    risky_ports = _risky_port_count(devices)
    if risky_ports:
        insights.append(f"{risky_ports} high-risk open port(s) need review.")
    if not insights:
        insights.append("No connection or security concerns were identified.")
    return insights[:5]


def infer_device_type(device: dict[str, object]) -> str:
    """Infer a display category from a device's available identity fields."""
    identity = " ".join(
        str(device.get(key, ""))
        for key in ("device_role", "hostname", "vendor", "nickname")
    ).casefold()
    identity = re.sub(r"[^a-z0-9]+", " ", identity)
    categories = (
        ("router", ("router", "gateway", "access point", "wi fi")),
        ("phone", ("phone", "iphone", "android", "mobile")),
        ("tv", ("television", "smart tv", "tv", "roku", "chromecast", "fire tv")),
        ("laptop", ("laptop", "notebook", "computer", "desktop", "windows pc", "macbook")),
        ("iot", ("camera", "printer", "thermostat", "smart", "sensor", "speaker", "plug")),
    )
    for device_type, keywords in categories:
        if any(f" {keyword} " in f" {identity} " for keyword in keywords):
            return device_type
    return "unknown"


class _ApiController:
    """Keep Python services and worker state outside the pywebview API object."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self.database = database or DatabaseManager()
        self._lock = threading.Lock()
        self._scan_cancel: threading.Event | None = None
        self._scan_thread: threading.Thread | None = None
        self._troubleshoot_thread: threading.Thread | None = None
        self._live_watch_stop: threading.Event | None = None
        self._live_watch_thread: threading.Thread | None = None
        self._network_info: dict[str, object] = {}
        self._last_troubleshoot: dict[str, object] = {}
        self._closed = False

    def _emit(self, event_name: str, payload: dict[str, object]) -> None:
        script = (
            "window.dispatchEvent(new CustomEvent("
            f"{json.dumps(event_name)}, "
            f"{{ detail: {json.dumps(payload)} }}));"
        )
        from blip.gui.web_window import emit_js

        emit_js(script)

    @staticmethod
    def _json_devices(
        devices: list[dict[str, object]],
        nicknames: dict[str, str],
    ) -> list[dict[str, object]]:
        result = []
        for original in devices:
            device = dict(original)
            mac = str(device.get("mac_address") or "").strip().lower().replace("-", ":")
            device["nickname"] = nicknames.get(mac, str(device.get("nickname") or ""))
            device["device_type"] = infer_device_type(device)
            result.append(device)
        return result

    def _scan_payload(
        self,
        scan: dict[str, object] | None,
        history: list[dict[str, object]] | None = None,
    ) -> dict[str, object]:
        nicknames = self.database.get_nicknames()
        current_scan = dict(scan) if scan is not None else None
        devices: list[dict[str, object]] = []
        if current_scan is not None:
            raw_devices = current_scan.get("devices")
            devices = self._json_devices(
                raw_devices if isinstance(raw_devices, list) else [],
                nicknames,
            )
            current_scan["devices"] = devices
        previous = None
        if current_scan is not None:
            previous = self.database.get_previous_scan_summary(
                exclude_scan_id=(
                    str(current_scan["scan_id"])
                    if current_scan.get("scan_id") is not None
                    else None
                )
            )
        action_plan = generate_action_plan(devices, previous) if current_scan else {}
        trend_points = []
        for item in history or []:
            score = item.get("health_score")
            if score is None:
                item_devices = item.get("devices")
                score = generate_action_plan(
                    item_devices if isinstance(item_devices, list) else []
                )["health"]["score"]
            trend_points.append(
                {
                    "scan_id": item.get("scan_id"),
                    "timestamp": item.get("timestamp") or item.get("started_at"),
                    "score": score,
                }
            )
        return {
            "latest_scan": current_scan,
            "history": history or [],
            "trend_points": trend_points,
            "nicknames": nicknames,
            "action_plan": action_plan,
            "radar_axes": compute_radar_axes(devices),
            "insights": build_insights(devices),
        }

    def get_initial_state(self) -> dict[str, object]:
        """Return persisted scan data and shared UI copy for initial rendering."""
        history = self.database.scan_history(limit=20)
        latest = history[0] if history else None
        state = self._scan_payload(latest, history)
        copy = {
            "buttons": dict(BUTTONS),
            "help_modal_title": HELP_MODAL_TITLE,
            "help_modal_intro": HELP_MODAL_INTRO,
            "help_items": [list(item) for item in HELP_ITEMS],
            "technical_help": {
                key: dict(value) for key, value in TECHNICAL_HELP.items()
            },
        }
        glossary = [
            {"term": item["label"], "definition": item["tooltip"]}
            for item in TECHNICAL_HELP.values()
        ]
        state.update({"copy": copy, "glossary": glossary})
        return state

    def start_scan(self) -> dict[str, object]:
        """Start a cancelable LAN discovery worker."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._scan_thread is not None and self._scan_thread.is_alive():
                return {"status": "already_running"}
            cancel_event = threading.Event()
            self._scan_cancel = cancel_event
            worker = threading.Thread(
                target=self._scan_worker,
                args=(cancel_event,),
                name="blip-network-scan",
                daemon=True,
            )
            self._scan_thread = worker
            worker.start()
        return {"status": "started"}

    def cancel_scan(self) -> dict[str, object]:
        """Request cancellation of the active discovery worker."""
        with self._lock:
            cancel_event = self._scan_cancel
        if cancel_event is None or cancel_event.is_set():
            return {"status": "not_running"}
        cancel_event.set()
        self._emit("blip:scan-cancelling", {"status": "cancelling"})
        return {"status": "cancelling"}

    def _scan_worker(self, cancel_event: threading.Event) -> None:
        started = time.perf_counter()
        try:
            network = get_local_network_info()
            self._network_info = {
                "ip_address": network.ip_address,
                "subnet": network.subnet,
            }
            self._emit(
                "blip:scan-started",
                {"subnet": network.subnet, "ip_address": network.ip_address},
            )

            def progress(completed: int, total: int, active: int) -> None:
                self._emit(
                    "blip:scan-progress",
                    {"completed": completed, "total": total, "active": active},
                )

            devices = discover_devices(
                network.subnet,
                progress_cb=progress,
                cancel_event=cancel_event,
            )
            with self._lock:
                if self._closed:
                    return
            previous = self.database.get_previous_scan_summary()
            known_macs = self.database.get_known_macs()
            nicknames = self.database.get_nicknames()
            flag_new_devices(devices, known_macs)
            for device in devices:
                mac = str(device.get("mac_address") or "").strip().lower().replace("-", ":")
                device["nickname"] = nicknames.get(mac, "")
                device["status"] = classify_status(
                    _number(device.get("avg_latency_ms")),
                    _number(device.get("packet_loss_pct")) or 0,
                )
                device["device_type"] = infer_device_type(device)

            action_plan = generate_action_plan(devices, previous)
            stats = calculate_statistics(devices)
            timestamp = datetime.now(timezone.utc).isoformat()
            scan_id = self.database.save_scan(
                network.subnet,
                devices,
                duration_sec=time.perf_counter() - started,
                health_score=int(action_plan["health"]["score"]),
                avg_latency=stats["average_latency_ms"],
                packet_loss=stats["average_packet_loss"],
            )
            self.database.upsert_device_profiles(devices, timestamp)
            scan = self.database.latest_scan()
            payload = self._scan_payload(scan)
            payload["cancelled"] = cancel_event.is_set()
            payload["scan_id"] = scan_id
            self._emit("blip:scan-complete", payload)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Network scan failed.")
            self._emit("blip:scan-error", {"message": str(exc)})
        finally:
            with self._lock:
                if self._scan_cancel is cancel_event:
                    self._scan_cancel = None

    def run_troubleshoot(self) -> dict[str, object]:
        """Run the fixed-endpoint connection diagnostic in a daemon worker."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if (
                self._troubleshoot_thread is not None
                and self._troubleshoot_thread.is_alive()
            ):
                return {"status": "already_running"}
            worker = threading.Thread(
                target=self._troubleshoot_worker,
                name="blip-troubleshoot",
                daemon=True,
            )
            self._troubleshoot_thread = worker
            worker.start()
        return {"status": "started"}

    def _troubleshoot_worker(self) -> None:
        try:
            result = run_quick_troubleshoot()
            self._last_troubleshoot = result
            self._emit("blip:troubleshoot-complete", result)
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Connection troubleshooting failed.")
            self._emit("blip:troubleshoot-error", {"message": str(exc)})

    def rename_device(self, mac: str, nickname: str) -> dict[str, object]:
        """Persist a device nickname and return the updated nickname mapping."""
        if not isinstance(mac, str) or not mac.strip():
            return {"status": "error", "message": "A device MAC address is required."}
        if not isinstance(nickname, str):
            return {"status": "error", "message": "Nickname must be text."}
        try:
            self.database.set_device_nickname(mac, nickname.strip())
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Device nickname could not be saved.")
            return {"status": "error", "message": str(exc)}
        return {"status": "saved", "nicknames": self.database.get_nicknames()}

    @staticmethod
    def _private_target(target: str) -> str:
        if not isinstance(target, str):
            raise ValueError("Choose a valid private IPv4 address.")
        target = target.strip()
        match = re.search(r"((?:\d{1,3}\.){3}\d{1,3})\s*$", target)
        candidate = match.group(1) if match else target
        try:
            address = ipaddress.ip_address(candidate)
        except (TypeError, ValueError) as exc:
            raise ValueError("Choose a valid private IPv4 address.") from exc
        if (
            not isinstance(address, ipaddress.IPv4Address)
            or not address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_unspecified
            or address.is_multicast
        ):
            raise ValueError("Live Watch is restricted to private IPv4 addresses.")
        return str(address)

    def start_live_watch(self, target: str) -> dict[str, object]:
        """Start a 1.2-second rolling ping monitor for a private LAN target."""
        try:
            address = self._private_target(target)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._live_watch_thread is not None and self._live_watch_thread.is_alive():
                return {"status": "already_running"}
            stop_event = threading.Event()
            self._live_watch_stop = stop_event
            worker = threading.Thread(
                target=self._live_watch_worker,
                args=(address, stop_event),
                name="blip-live-watch",
                daemon=True,
            )
            self._live_watch_thread = worker
            worker.start()
        return {"status": "started", "target": address}

    def _live_watch_worker(
        self,
        address: str,
        stop_event: threading.Event,
    ) -> None:
        samples: deque[float | None] = deque(maxlen=30)
        maximums: deque[float | None] = deque(maxlen=30)
        while not stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                result = ping_metrics(address, count=1)
            except (OSError, ValueError, RuntimeError) as exc:
                logger.exception("Live Watch failed for %s.", address)
                self._emit("blip:live-watch-error", {"target": address, "message": str(exc)})
                return
            raw_latency = _metric_value(result, "avg_latency_ms", "avg_latency")
            raw_maximum = _metric_value(result, "max_latency_ms", "max_latency")
            packet_loss = _metric_value(result, "packet_loss_pct", "packet_loss")
            reachable = raw_latency is not None and (
                packet_loss is None or packet_loss < 100
            )
            samples.append(raw_latency if reachable else None)
            maximums.append(
                (raw_maximum if raw_maximum is not None else raw_latency)
                if reachable
                else None
            )
            valid = [sample for sample in samples if sample is not None]
            valid_maximums = [sample for sample in maximums if sample is not None]
            self._emit(
                "blip:live-watch-tick",
                {
                    "target": address,
                    "sample": samples[-1],
                    "samples": list(samples),
                    "average_latency_ms": round(sum(valid) / len(valid), 2) if valid else None,
                    "max_latency_ms": (
                        round(max(valid_maximums), 2) if valid_maximums else None
                    ),
                    "packet_loss_pct": round(
                        sum(sample is None for sample in samples) / len(samples) * 100,
                        2,
                    ),
                },
            )
            stop_event.wait(max(0.0, 1.2 - (time.monotonic() - cycle_started)))

    def stop_live_watch(self) -> dict[str, object]:
        """Stop the active Live Watch loop."""
        with self._lock:
            stop_event = self._live_watch_stop
            worker = self._live_watch_thread
        if stop_event is None or worker is None or not worker.is_alive():
            return {"status": "not_running"}
        stop_event.set()
        if worker is not threading.current_thread():
            worker.join(timeout=3.0)
        if worker.is_alive():
            logger.warning("Live Watch worker did not stop within the timeout.")
            return {"status": "error", "message": "Live Watch is still stopping."}
        return {"status": "stopped"}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        """Scan common ports on a private IPv4 device in a daemon worker."""
        try:
            target = self._private_target(ip)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        worker = threading.Thread(
            target=self._port_scan_worker,
            args=(target,),
            name="blip-port-scan",
            daemon=True,
        )
        worker.start()
        return {"status": "started", "target": target}

    def _port_scan_worker(self, target: str) -> None:
        try:
            ports = scan_ports(target)
            self._emit(
                "blip:port-scan-complete",
                {"ip_address": target, "open_ports": ports},
            )
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Port scan failed for %s.", target)
            self._emit(
                "blip:port-scan-error",
                {"ip_address": target, "message": str(exc)},
            )

    def _report_snapshot(
        self,
    ) -> tuple[
        list[dict[str, object]],
        dict[str, object],
        dict[str, object],
        dict[str, object],
    ]:
        latest = self.database.latest_scan()
        nicknames = self.database.get_nicknames()
        devices = self._json_devices(
            latest.get("devices", []) if latest else [],
            nicknames,
        )
        metadata = dict(latest or {})
        metadata.pop("devices", None)
        network_info = dict(self._network_info)
        if latest and latest.get("subnet"):
            network_info.setdefault("subnet", latest["subnet"])
        return devices, metadata, network_info, self._last_troubleshoot or {}

    def _export_report(self, extension: str) -> dict[str, object]:
        try:
            from blip.gui.web_window import save_file_dialog

            dialog_result = save_file_dialog(extension)
            if dialog_result["status"] != "selected":
                return dialog_result
            destination = str(dialog_result["path"])
            devices, metadata, network_info, troubleshoot = self._report_snapshot()
            action_plan = generate_action_plan(devices)
            stats = calculate_statistics(devices)
            generator = generate_pdf_report if extension == "pdf" else generate_html_report
            output = generator(
                devices,
                destination,
                network_info=network_info,
                ping_results=stats,
                scan_metadata=metadata,
                action_plan=action_plan,
                troubleshoot_result=troubleshoot,
            )
            return {"status": "saved", "path": str(output)}
        except (ImportError, OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not export the %s report.", extension.upper())
            return {"status": "error", "path": None, "message": str(exc)}

    def export_html(self) -> dict[str, object]:
        """Open a save dialog and generate an HTML report."""
        return self._export_report("html")

    def export_pdf(self) -> dict[str, object]:
        """Open a save dialog and generate a PDF report."""
        return self._export_report("pdf")

    @staticmethod
    def _copy_to_clipboard(text: str) -> None:
        if os.name == "nt":
            try:
                subprocess.run(
                    ["clip"],
                    input=text,
                    text=True,
                    check=True,
                    timeout=5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return
            except (OSError, subprocess.SubprocessError):
                logger.warning("Windows clip utility was unavailable; using Tkinter fallback.")
        import tkinter

        root = None
        try:
            root = tkinter.Tk()
            root.withdraw()
            root.clipboard_clear()
            root.clipboard_append(text)
            root.update()
        except tkinter.TclError as exc:
            raise RuntimeError("The system clipboard is unavailable.") from exc
        finally:
            if root is not None:
                try:
                    root.destroy()
                except tkinter.TclError:
                    logger.debug("Tkinter clipboard window was already closed.")

    def copy_support_summary(self) -> dict[str, object]:
        """Copy the generated support summary and return it for the web UI."""
        try:
            devices, metadata, network_info, troubleshoot = self._report_snapshot()
            action_plan = generate_action_plan(devices)
            scan_data = {
                **metadata,
                "devices": devices,
                "network_info": network_info,
            }
            summary = format_support_summary(
                scan_data,
                action_plan,
                troubleshoot_result=troubleshoot,
            )
            self._copy_to_clipboard(summary)
            return {"status": "copied", "text": summary}
        except (ImportError, OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not copy the support summary.")
            return {"status": "error", "text": "", "message": str(exc)}

    def shutdown(self) -> None:
        """Signal active background workers to stop as the window closes."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._scan_cancel is not None:
                self._scan_cancel.set()
            if self._live_watch_stop is not None:
                self._live_watch_stop.set()
            scan_thread = self._scan_thread
            live_thread = self._live_watch_thread
        current_thread = threading.current_thread()
        for worker in (scan_thread, live_thread):
            if worker is not None and worker is not current_thread:
                worker.join(timeout=1.0)


_CONTROLLER_LOCK = threading.Lock()
_CONTROLLERS: dict[int, _ApiController] = {}


def _controller_for(api: BlipWebApi) -> _ApiController | None:
    with _CONTROLLER_LOCK:
        return _CONTROLLERS.get(api._controller_id)


class BlipWebApi:
    """Expose only JSON-safe handles and methods to pywebview."""

    __slots__ = ("_controller_id",)

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self._controller_id = id(self)
        with _CONTROLLER_LOCK:
            _CONTROLLERS[self._controller_id] = _ApiController(database)

    def get_initial_state(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.get_initial_state() if controller else {"status": "closed"}

    def start_scan(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.start_scan() if controller else {"status": "closed"}

    def cancel_scan(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.cancel_scan() if controller else {"status": "closed"}

    def run_troubleshoot(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.run_troubleshoot() if controller else {"status": "closed"}

    def rename_device(self, mac: str, nickname: str) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.rename_device(mac, nickname)
            if controller
            else {"status": "closed"}
        )

    def start_live_watch(self, target: str) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.start_live_watch(target)
            if controller
            else {"status": "closed"}
        )

    def stop_live_watch(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.stop_live_watch() if controller else {"status": "closed"}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.scan_device_ports(ip) if controller else {"status": "closed"}

    def export_html(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_html() if controller else {"status": "closed"}

    def export_pdf(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_pdf() if controller else {"status": "closed"}

    def copy_support_summary(self) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.copy_support_summary()
            if controller
            else {"status": "closed", "text": ""}
        )

    def shutdown(self) -> None:
        controller = _controller_for(self)
        if controller is None:
            return
        controller.shutdown()
        with _CONTROLLER_LOCK:
            _CONTROLLERS.pop(self._controller_id, None)