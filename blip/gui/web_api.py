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
    RADAR_AXES,
    analyze_open_ports,
    build_insights,
    calculate_network_health,
    calculate_statistics,
    classify_status,
    compute_radar_axes,
    compute_radar_details,
    evaluate_scan_ground_truth,
    flag_new_devices,
    generate_action_plan,
    infer_device_type,
    resolve_device_name,
    score_band,
)
from blip.core.oui_lookup import get_oui_registry_meta, lookup_vendor_info
from blip.core.scanner import (
    discover_devices,
    get_local_network_info,
    ping_metrics,
    scan_all_device_ports,
    scan_ports,
)
from blip.core.troubleshooter import (
    get_default_gateway,
    probe_wan_connectivity,
    run_quick_troubleshoot,
)
from blip.database.db_manager import DatabaseManager
from blip.gui.copy import BUTTONS, HELP_ITEMS, HELP_MODAL_INTRO, HELP_MODAL_TITLE, TECHNICAL_HELP
from blip.reporting.report_generator import (
    format_support_summary,
    generate_html_report,
    generate_pdf_report,
)

logger = logging.getLogger(__name__)


def _normalize_ports(raw_ports: object) -> list[int]:
    if not isinstance(raw_ports, (list, tuple, set)):
        return []
    ports: list[int] = []
    for port in raw_ports:
        if isinstance(port, bool):
            continue
        try:
            parsed = int(port)
        except (TypeError, ValueError):
            continue
        if 0 < parsed <= 65535:
            ports.append(parsed)
    return sorted(set(ports))


def _number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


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


def _is_reachable_row(device: Mapping[str, object]) -> bool:
    if device.get("host_up") is False:
        return False
    status = str(device.get("status", "")).strip().lower()
    if status == "unreachable":
        return False
    loss = _metric_value(device, "packet_loss_pct", "packet_loss")
    return loss is None or loss < 100.0


def _reachable_device_values(
    devices: list[dict[str, object]],
    *keys: str,
) -> list[float]:
    values = []
    for device in devices:
        if not _is_reachable_row(device):
            continue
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


def _wan_status_from_troubleshoot(troubleshoot: object) -> dict[str, object] | None:
    if not isinstance(troubleshoot, Mapping) or not troubleshoot:
        return None
    hops = troubleshoot.get("hops")
    if not isinstance(hops, Mapping):
        fault = troubleshoot.get("fault_layer")
        if fault is None:
            return None
        fault_str = str(fault).strip().lower()
        return {
            "internet_reachable": fault_str in {"none", "dns"},
            "dns_resolved": fault_str == "none",
            "fault_layer": fault_str or None,
        }
    internet = hops.get("internet")
    dns = hops.get("dns")
    internet_reachable = (
        bool(internet.get("reachable"))
        if isinstance(internet, Mapping) and "reachable" in internet
        else None
    )
    dns_resolved = (
        bool(dns.get("resolved"))
        if isinstance(dns, Mapping) and "resolved" in dns
        else None
    )
    fault = troubleshoot.get("fault_layer")
    return {
        "internet_reachable": internet_reachable,
        "dns_resolved": dns_resolved,
        "fault_layer": str(fault).strip().lower() if fault else None,
    }


def _wan_status_from_scan(
    scan: Mapping[str, object] | None,
    fallback_troubleshoot: Mapping[str, object] | None = None,
) -> dict[str, object] | None:
    if isinstance(scan, Mapping):
        raw_wan = scan.get("wan_reachable")
        raw_dns = scan.get("dns_resolved")
        raw_fault = scan.get("fault_layer")
        if raw_wan is not None or raw_dns is not None or raw_fault is not None:
            return {
                "internet_reachable": None if raw_wan is None else bool(raw_wan),
                "dns_resolved": None if raw_dns is None else bool(raw_dns),
                "fault_layer": str(raw_fault).strip().lower() if raw_fault else None,
            }
    return _wan_status_from_troubleshoot(fallback_troubleshoot)


class _ApiController:
    """Keep Python services and worker state outside the pywebview API object."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self.database = database or DatabaseManager()
        self._lock = threading.Lock()
        self._reset_epoch = 0
        self._scan_cancel: threading.Event | None = None
        self._scan_thread: threading.Thread | None = None
        self._troubleshoot_thread: threading.Thread | None = None
        self._live_watch_stop: threading.Event | None = None
        self._live_watch_thread: threading.Thread | None = None
        self._port_scan_threads: list[threading.Thread] = []
        self._network_info: dict[str, object] = {}
        self._last_troubleshoot: dict[str, object] = {}
        self._latest_scan: dict[str, object] | None = None
        self._closed = False

    def _is_stale_or_closed(self, epoch: int) -> bool:
        with self._lock:
            return self._closed or self._reset_epoch != epoch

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
        vendor_overrides: dict[str, str] | None = None,
    ) -> list[dict[str, object]]:
        result = []
        overrides = vendor_overrides or {}
        for original in devices:
            device = dict(original)
            mac = DatabaseManager.normalize_mac(device.get("mac_address"))
            override = overrides.get(mac, "") if mac else ""
            if mac:
                device["mac_address"] = mac
                device["nickname"] = nicknames.get(mac, "")
            else:
                device["nickname"] = ""
            vendor_info = lookup_vendor_info(
                mac or str(device.get("mac_address") or ""),
                user_override=override,
            )
            source = str(vendor_info["source"])
            if source in {"user", "ieee", "private"} and vendor_info["vendor"]:
                device["vendor"] = str(vendor_info["vendor"])
            else:
                existing_vendor = str(device.get("vendor") or "").strip()
                if existing_vendor.casefold() in {"", "unknown", "unknown vendor", "unknown oui"}:
                    device["vendor"] = "Unknown Vendor"
            device["vendor_override"] = override
            device["vendor_source"] = source
            device["randomized_mac"] = bool(vendor_info["randomized"])
            if str(device.get("status") or "").strip().lower() == "unreachable":
                device["avg_latency"] = None
                device["avg_latency_ms"] = None
                device["max_latency"] = None
                device["max_latency_ms"] = None
                device["latency_ms"] = None
            ports = _normalize_ports(device.get("open_ports"))
            device["open_ports"] = ports
            device["open_port_details"] = analyze_open_ports(ports)
            device["device_type"] = infer_device_type(device)
            device["display_name"] = resolve_device_name(device)
            result.append(device)
        return result

    @staticmethod
    def _build_scan_comparison(
        current_scan: dict[str, object] | None,
        devices: list[dict[str, object]],
        ground_truth: dict[str, object],
        previous: dict[str, object] | None,
    ) -> dict[str, object]:
        if current_scan is None:
            return {
                "has_previous": False,
                "previous_score": None,
                "score_delta": None,
                "new_devices_count": 0,
                "previous_device_count": None,
                "current_device_count": 0,
                "device_delta": None,
                "previous_latency_ms": None,
                "current_latency_ms": None,
                "latency_delta_ms": None,
                "previous_max_latency_ms": None,
                "current_max_latency_ms": None,
                "max_latency_delta_ms": None,
                "previous_loss_pct": None,
                "current_loss_pct": None,
                "loss_delta_pct": None,
                "summary_text": "No scan recorded yet.",
            }
        summary = ground_truth.get("summary")
        summary_dict = summary if isinstance(summary, dict) else {}
        health = ground_truth.get("health")
        health_dict = health if isinstance(health, dict) else {}
        current_score = health_dict.get("score")
        if current_score is None:
            current_score = current_scan.get("health_score")

        current_latency = _number(summary_dict.get("avg_latency_ms"))
        if current_latency is None:
            raw_scan_lat = _number(current_scan.get("avg_latency"))
            reachable_lats = _reachable_device_values(
                devices, "avg_latency_ms", "avg_latency", "latency_ms"
            )
            current_latency = (
                raw_scan_lat
                if (raw_scan_lat is not None and reachable_lats)
                else (sum(reachable_lats) / len(reachable_lats) if reachable_lats else None)
            )
        current_max_latency = _number(summary_dict.get("max_latency_ms"))
        current_loss = _number(summary_dict.get("packet_loss_pct"))
        if current_loss is None:
            current_loss = _number(current_scan.get("packet_loss"))

        current_device_count = len(devices)
        new_devices_count = sum(1 for item in devices if item.get("is_new"))
        if previous is None:
            return {
                "has_previous": False,
                "previous_score": None,
                "score_delta": None,
                "new_devices_count": new_devices_count,
                "previous_device_count": None,
                "current_device_count": current_device_count,
                "device_delta": None,
                "previous_latency_ms": None,
                "current_latency_ms": (
                    int(round(float(current_latency)))
                    if current_latency is not None
                    else None
                ),
                "latency_delta_ms": None,
                "previous_max_latency_ms": None,
                "current_max_latency_ms": (
                    int(round(float(current_max_latency)))
                    if current_max_latency is not None
                    else None
                ),
                "max_latency_delta_ms": None,
                "previous_loss_pct": None,
                "current_loss_pct": (
                    round(float(current_loss), 1)
                    if current_loss is not None
                    else None
                ),
                "loss_delta_pct": None,
                "summary_text": (
                    f"First recorded scan · {new_devices_count} new "
                    f"{'device' if new_devices_count == 1 else 'devices'}"
                    if new_devices_count
                    else "First recorded baseline scan."
                ),
            }
        prev_score = _number(previous.get("health_score"))
        score_delta: int | None = None
        if current_score is not None and prev_score is not None:
            score_delta = int(round(float(current_score))) - int(round(prev_score))
        prev_latency = _number(previous.get("avg_latency"))
        latency_delta: int | None = None
        if current_latency is not None and prev_latency is not None:
            latency_delta = int(round(float(current_latency))) - int(round(prev_latency))
        prev_max_latency = _number(previous.get("max_latency"))
        max_latency_delta: int | None = None
        if current_max_latency is not None and prev_max_latency is not None:
            max_latency_delta = int(round(float(current_max_latency))) - int(round(prev_max_latency))
        prev_loss = _number(previous.get("packet_loss"))
        loss_delta: float | None = None
        if current_loss is not None and prev_loss is not None:
            loss_delta = round(float(current_loss) - float(prev_loss), 1)
        prev_device_count = previous.get("device_count")
        device_delta: int | None = None
        if prev_device_count is not None:
            device_delta = current_device_count - int(prev_device_count)
        parts: list[str] = []
        if score_delta is not None:
            sign = "+" if score_delta > 0 else ""
            parts.append(f"Score {sign}{score_delta}")
        parts.append(
            f"{new_devices_count} new {'device' if new_devices_count == 1 else 'devices'}"
        )
        if latency_delta is not None:
            sign = "+" if latency_delta > 0 else ""
            parts.append(f"{sign}{latency_delta} ms avg latency")
        return {
            "has_previous": True,
            "previous_score": int(round(prev_score)) if prev_score is not None else None,
            "score_delta": score_delta,
            "new_devices_count": new_devices_count,
            "previous_device_count": int(prev_device_count) if prev_device_count is not None else None,
            "current_device_count": current_device_count,
            "device_delta": device_delta,
            "previous_latency_ms": (
                int(round(prev_latency)) if prev_latency is not None else None
            ),
            "current_latency_ms": (
                int(round(float(current_latency))) if current_latency is not None else None
            ),
            "latency_delta_ms": latency_delta,
            "previous_max_latency_ms": (
                int(round(prev_max_latency)) if prev_max_latency is not None else None
            ),
            "current_max_latency_ms": (
                int(round(float(current_max_latency))) if current_max_latency is not None else None
            ),
            "max_latency_delta_ms": max_latency_delta,
            "previous_loss_pct": (
                round(prev_loss, 1) if prev_loss is not None else None
            ),
            "current_loss_pct": (
                round(float(current_loss), 1) if current_loss is not None else None
            ),
            "loss_delta_pct": loss_delta,
            "summary_text": " · ".join(parts),
        }

    def _scan_payload(
        self,
        scan: dict[str, object] | None,
        history: list[dict[str, object]] | None = None,
    ) -> dict[str, object]:
        nicknames = self.database.get_nicknames()
        vendor_overrides = self.database.get_vendor_overrides()
        expected_findings = self.database.get_expected_findings()
        with self._lock:
            last_troubleshoot = dict(self._last_troubleshoot) if self._last_troubleshoot else {}
        current_scan = dict(scan) if scan is not None else None
        devices: list[dict[str, object]] = []
        if current_scan is not None:
            raw_devices = current_scan.get("devices")
            devices = self._json_devices(
                raw_devices if isinstance(raw_devices, list) else [],
                nicknames,
                vendor_overrides,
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
        wan_status = _wan_status_from_scan(current_scan, last_troubleshoot) if current_scan else None
        ground_truth = evaluate_scan_ground_truth(
            devices,
            previous_summary=previous,
            expected_findings=expected_findings,
            wan_status=wan_status,
        )
        action_plan = ground_truth["action_plan"] if current_scan else {}
        radar_axes = ground_truth["radar_axes"]
        radar_details = ground_truth["radar_details"]
        summary = ground_truth["summary"]
        resolved_wan = ground_truth["wan_status"]
        security_findings = ground_truth["security_findings"] if current_scan else []
        insights = ground_truth["insights"]

        if current_scan is not None:
            current_health = ground_truth["health"]
            current_scan["avg_latency"] = summary["avg_latency_ms"]
            current_scan["max_latency"] = summary["max_latency_ms"]
            current_scan["packet_loss"] = summary["packet_loss_pct"]
            current_scan["health_label"] = current_health["label"]
            current_scan["health_tone"] = current_health["tone"]
            current_scan["wan_reachable"] = resolved_wan["internet_reachable"]
            current_scan["dns_resolved"] = resolved_wan["dns_resolved"]
            current_scan["fault_layer"] = resolved_wan["fault_layer"]
            current_scan["radar_axes"] = radar_axes
            if current_scan.get("health_score") is None:
                current_scan["health_score"] = current_health["score"]

        enriched_history: list[dict[str, object]] = []
        latest_key = (
            str(current_scan.get("scan_id") or current_scan.get("id") or "")
            if current_scan is not None
            else ""
        )
        for index, raw_item in enumerate(list(history or [])):
            item = dict(raw_item)
            item_devices = self._json_devices(
                item.get("devices") if isinstance(item.get("devices"), list) else [],
                nicknames,
                vendor_overrides,
            )
            item["devices"] = item_devices
            item_key = str(item.get("scan_id") or item.get("id") or "")
            is_latest = index == 0 or (bool(latest_key) and item_key == latest_key)
            if is_latest and current_scan is not None:
                item_gt = ground_truth
            else:
                item_wan = _wan_status_from_scan(item, None)
                item_gt = evaluate_scan_ground_truth(
                    item_devices,
                    expected_findings=expected_findings,
                    wan_status=item_wan,
                )
            item_health = item_gt["health"]
            item_summary = item_gt["summary"]
            item_score = item.get("health_score")
            if item_score is None:
                item_score = item_health["score"]
                item["health_score"] = item_score
            # Preserve persisted score labels when score differs from recomputed defaults while retaining factor cap.
            if item.get("health_score") is not None and int(item["health_score"]) != int(item_health["score"]):
                band_label, band_tone = score_band(int(item["health_score"]))
                item["health_label"] = band_label
                item["health_tone"] = band_tone
            else:
                item["health_label"] = item_health["label"]
                item["health_tone"] = item_health["tone"]
            item["radar_axes"] = item_gt["radar_axes"]
            persisted_lat = _number(item.get("avg_latency"))
            item_lat = (
                round(persisted_lat, 2)
                if (persisted_lat is not None and item_summary["reachable_count"] > 0)
                else item_summary["avg_latency_ms"]
            )
            item["avg_latency"] = item_lat
            item["max_latency"] = item_summary["max_latency_ms"]
            enriched_history.append(item)

        trend_points = []
        for item in reversed(enriched_history):
            score = item.get("health_score")
            trend_points.append(
                {
                    "scan_id": item.get("scan_id"),
                    "timestamp": item.get("timestamp") or item.get("started_at"),
                    "score": score,
                    "avg_latency": item.get("avg_latency"),
                }
            )

        network_info = self._current_network_info(current_scan)
        with self._lock:
            self._latest_scan = current_scan
        scan_comparison = self._build_scan_comparison(
            current_scan, devices, ground_truth, previous
        )
        return {
            "latest_scan": current_scan,
            "history": enriched_history,
            "trend_points": trend_points,
            "nicknames": nicknames,
            "expected_findings": expected_findings,
            "action_plan": action_plan,
            "scan_comparison": scan_comparison,
            "radar_axes": radar_axes,
            "radar_details": radar_details,
            "summary": summary,
            "wan_status": resolved_wan,
            "security_findings": security_findings,
            "network_info": network_info,
            "gateway_ip": str(network_info.get("gateway_ip") or ""),
            "network_cidr": str(network_info.get("network_cidr") or network_info.get("subnet") or ""),
            "insights": insights,
        }

    def _synced_state_snapshot(self, *, sync_db_score: bool = False) -> dict[str, object]:
        """Re-evaluate persisted state cleanly and optionally sync recalculated latest score."""
        history = self.database.scan_history(limit=20)
        latest = history[0] if history else None
        state = self._scan_payload(latest, history)
        if sync_db_score and state["latest_scan"] is not None:
            health = state["action_plan"].get("health") if isinstance(state["action_plan"], dict) else None
            new_score = health.get("score") if isinstance(health, dict) else None
            old_score = state["latest_scan"].get("health_score")
            if new_score is not None and old_score != new_score:
                scan_key = state["latest_scan"].get("scan_id") or state["latest_scan"].get("id")
                self.database.update_scan_ground_truth(scan_key, health_score=int(new_score))
                state["latest_scan"]["health_score"] = int(new_score)
                state["latest_scan"]["health_label"] = health["label"]
                state["latest_scan"]["health_tone"] = health["tone"]
                if state["history"]:
                    state["history"][0]["health_score"] = int(new_score)
                    state["history"][0]["health_label"] = health["label"]
                    state["history"][0]["health_tone"] = health["tone"]
                if state["trend_points"]:
                    state["trend_points"][-1]["score"] = int(new_score)
                if isinstance(state.get("scan_comparison"), dict) and state["scan_comparison"].get("has_previous"):
                    prev_s = state["scan_comparison"].get("previous_score")
                    if prev_s is not None:
                        state["scan_comparison"]["score_delta"] = int(new_score) - int(prev_s)
        return state

    def _current_network_info(
        self, scan: dict[str, object] | None = None
    ) -> dict[str, str]:
        with self._lock:
            cached = dict(self._network_info)
        if cached:
            info = {
                "ip_address": str(cached.get("ip_address") or ""),
                "subnet": str(cached.get("subnet") or ""),
                "gateway_ip": str(cached.get("gateway_ip") or ""),
            }
        else:
            try:
                detected = get_local_network_info()
                info = {
                    "ip_address": detected.ip_address,
                    "subnet": detected.subnet,
                    "interface": detected.interface,
                    "gateway_ip": "",
                }
                with self._lock:
                    self._network_info = dict(info)
            except (OSError, RuntimeError, ValueError):
                info = {"ip_address": "", "subnet": "", "gateway_ip": ""}
        if scan:
            scan_subnet = str(scan.get("subnet") or scan.get("network") or "")
            if scan_subnet and not info.get("subnet"):
                info["subnet"] = scan_subnet
            if not info.get("gateway_ip") and isinstance(scan.get("devices"), list):
                for dev in scan["devices"]:
                    if (
                        isinstance(dev, dict)
                        and str(dev.get("device_role") or "").strip().lower() == "main router"
                        and dev.get("ip_address")
                    ):
                        info["gateway_ip"] = str(dev["ip_address"])
                        break
        if not info.get("gateway_ip"):
            try:
                gateway = get_default_gateway()
                if gateway:
                    info["gateway_ip"] = str(gateway)
                    with self._lock:
                        if self._network_info:
                            self._network_info["gateway_ip"] = str(gateway)
            except (OSError, RuntimeError, ValueError):
                pass
        info["network_cidr"] = info.get("subnet", "")
        return info

    def get_initial_state(self) -> dict[str, object]:
        """Return persisted scan data and shared UI copy for initial rendering."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        state = self._synced_state_snapshot(sync_db_score=False)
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
        registry_meta = get_oui_registry_meta()
        state.update(
            {
                "copy": copy,
                "glossary": glossary,
                "oui_built": registry_meta["built"],
                "oui_count": registry_meta["count"],
            }
        )
        return state

    def start_scan(self) -> dict[str, object]:
        """Start a cancelable LAN discovery worker."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._scan_thread is not None and self._scan_thread.is_alive():
                return {"status": "already_running"}
            cancel_event = threading.Event()
            epoch = self._reset_epoch
            self._scan_cancel = cancel_event
            worker = threading.Thread(
                target=self._scan_worker,
                args=(cancel_event, epoch),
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

    def _scan_worker(self, cancel_event: threading.Event, epoch: int) -> None:
        started = time.perf_counter()
        try:
            network = get_local_network_info()
            with self._lock:
                if self._closed or self._reset_epoch != epoch:
                    return
                gateway = str(
                    self._network_info.get("gateway_ip")
                    or getattr(network, "gateway_ip", "")
                    or ""
                )
                self._network_info = {
                    "ip_address": network.ip_address,
                    "subnet": network.subnet,
                    "gateway_ip": gateway,
                }
            self._emit(
                "blip:scan-started",
                {
                    "subnet": network.subnet,
                    "network_cidr": network.subnet,
                    "ip_address": network.ip_address,
                    "gateway_ip": gateway,
                },
            )

            def progress(completed: int, total: int, active: int) -> None:
                if not self._is_stale_or_closed(epoch):
                    self._emit(
                        "blip:scan-progress",
                        {"completed": completed, "total": total, "active": active},
                    )

            devices = discover_devices(
                network.subnet,
                progress_cb=progress,
                cancel_event=cancel_event,
            )
            if self._is_stale_or_closed(epoch):
                return

            reachable_devices = [
                dev
                for dev in devices
                if str(dev.get("status") or "").strip().lower() != "unreachable"
                and (_number(dev.get("packet_loss_pct")) or 0.0) < 100.0
            ]
            if not cancel_event.is_set() and reachable_devices:
                total_active = len(reachable_devices)
                device_word = "device" if total_active == 1 else "devices"
                self._emit(
                    "blip:scan-progress",
                    {
                        "phase": "ports",
                        "completed": 0,
                        "total": total_active,
                        "active": total_active,
                        "message": f"Checking open ports on {total_active} active {device_word}...",
                    },
                )

                def port_progress(completed: int, total: int, _ip: str = "") -> None:
                    if not self._is_stale_or_closed(epoch):
                        self._emit(
                            "blip:scan-progress",
                            {
                                "phase": "ports",
                                "completed": completed,
                                "total": total,
                                "active": total_active,
                                "message": (
                                    f"Checking open ports on {total} active {device_word}... "
                                    f"({completed}/{total})"
                                ),
                            },
                        )

                scan_all_device_ports(
                    devices,
                    cancel_event=cancel_event,
                    progress_cb=port_progress,
                )
            if self._is_stale_or_closed(epoch):
                return

            wan_probe: dict[str, object] | None = None
            if not cancel_event.is_set():
                try:
                    wan_probe = probe_wan_connectivity()
                except (OSError, ValueError, RuntimeError):
                    wan_probe = None

            if self._is_stale_or_closed(epoch):
                return

            previous = self.database.get_previous_scan_summary()
            known_macs = self.database.get_known_macs()
            nicknames = self.database.get_nicknames()
            vendor_overrides = self.database.get_vendor_overrides()
            expected_findings = self.database.get_expected_findings()
            flag_new_devices(devices, known_macs)
            for device in devices:
                mac = DatabaseManager.normalize_mac(device.get("mac_address"))
                override = vendor_overrides.get(mac, "") if mac else ""
                if mac:
                    device["mac_address"] = mac
                    device["nickname"] = nicknames.get(mac, "")
                else:
                    device["nickname"] = ""
                vendor_info = lookup_vendor_info(
                    mac or str(device.get("mac_address") or ""),
                    user_override=override,
                )
                device["vendor"] = str(vendor_info["vendor"] or "Unknown Vendor")
                device["vendor_override"] = override
                device["vendor_source"] = str(vendor_info["source"])
                device["randomized_mac"] = bool(vendor_info["randomized"])
                device["status"] = classify_status(
                    _number(device.get("avg_latency_ms")),
                    _number(device.get("packet_loss_pct")) or 0,
                )
                device["device_type"] = infer_device_type(device)

            ground_truth = evaluate_scan_ground_truth(
                devices,
                previous_summary=previous,
                expected_findings=expected_findings,
                wan_status=wan_probe,
            )
            summary = ground_truth["summary"]
            resolved_wan = ground_truth["wan_status"]
            if self._is_stale_or_closed(epoch):
                return

            timestamp = datetime.now(timezone.utc).isoformat()
            scan_id = self.database.save_scan(
                network.subnet,
                devices,
                duration_sec=time.perf_counter() - started,
                health_score=int(ground_truth["health"]["score"]),
                avg_latency=summary["avg_latency_ms"],
                packet_loss=summary["packet_loss_pct"],
                wan_reachable=resolved_wan["internet_reachable"],
                dns_resolved=resolved_wan["dns_resolved"],
                fault_layer=resolved_wan["fault_layer"],
            )
            self.database.upsert_device_profiles(devices, timestamp)
            if self._is_stale_or_closed(epoch):
                return

            history = self.database.scan_history(limit=20)
            scan = history[0] if history else self.database.latest_scan()
            payload = self._scan_payload(scan, history)
            payload["cancelled"] = cancel_event.is_set()
            payload["scan_id"] = scan_id
            if not self._is_stale_or_closed(epoch):
                self._emit("blip:scan-complete", payload)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Network scan failed.")
            if not self._is_stale_or_closed(epoch):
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
            epoch = self._reset_epoch
            worker = threading.Thread(
                target=self._troubleshoot_worker,
                args=(epoch,),
                name="blip-troubleshoot",
                daemon=True,
            )
            self._troubleshoot_thread = worker
            worker.start()
        return {"status": "started"}

    def _troubleshoot_worker(self, epoch: int) -> None:
        try:
            result = run_quick_troubleshoot()
            if self._is_stale_or_closed(epoch):
                return
            with self._lock:
                self._last_troubleshoot = result
            wan = _wan_status_from_troubleshoot(result) or {}
            if self.database.latest_scan() is not None and wan:
                self.database.update_scan_ground_truth(
                    wan_reachable=wan.get("internet_reachable"),
                    dns_resolved=wan.get("dns_resolved"),
                    fault_layer=wan.get("fault_layer"),
                )
            if self._is_stale_or_closed(epoch):
                return
            state = self._synced_state_snapshot(sync_db_score=True)
            if not self._is_stale_or_closed(epoch):
                self._emit(
                    "blip:troubleshoot-complete",
                    {**result, "wan_status": wan, "state": state},
                )
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Connection troubleshooting failed.")
            if not self._is_stale_or_closed(epoch):
                self._emit("blip:troubleshoot-error", {"message": str(exc)})

    def rename_device(self, mac: str, nickname: str) -> dict[str, object]:
        """Persist a device nickname and return synced nicknames and latest scan state."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        normalized_mac = DatabaseManager.normalize_mac(mac)
        if not normalized_mac:
            return {
                "status": "error",
                "message": "This device has no valid MAC address, so it cannot be renamed.",
            }
        if not isinstance(nickname, str):
            return {"status": "error", "message": "Nickname must be text."}
        cleaned = nickname.strip()
        try:
            self.database.set_device_nickname(normalized_mac, cleaned)
            state = self._synced_state_snapshot(sync_db_score=False)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Device nickname could not be saved.")
            return {"status": "error", "message": str(exc)}
        latest_scan = state["latest_scan"]
        latest_devices = (
            latest_scan.get("devices", []) if isinstance(latest_scan, dict) else []
        )
        return {
            "status": "saved",
            "mac_address": normalized_mac,
            "nickname": cleaned,
            **state,
            "devices": latest_devices,
        }

    def set_device_vendor(self, mac: str, vendor: str) -> dict[str, object]:
        """Persist or clear a custom vendor override and return synced latest scan state."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        normalized_mac = DatabaseManager.normalize_mac(mac)
        if not normalized_mac:
            return {
                "status": "error",
                "message": "This device has no valid MAC address, so its vendor cannot be customized.",
            }
        if not isinstance(vendor, str):
            return {"status": "error", "message": "Vendor must be text."}
        cleaned = vendor.strip()
        try:
            self.database.set_device_vendor(normalized_mac, cleaned)
            state = self._synced_state_snapshot(sync_db_score=False)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Device vendor override could not be saved.")
            return {"status": "error", "message": str(exc)}
        latest_scan = state["latest_scan"]
        latest_devices = (
            latest_scan.get("devices", []) if isinstance(latest_scan, dict) else []
        )
        return {
            "status": "saved",
            "mac_address": normalized_mac,
            "vendor": cleaned,
            **state,
            "devices": latest_devices,
        }

    def get_device_history(self, identifier: str, limit: int = 12) -> dict[str, object]:
        """Return recent scan latency entries for one device matched by MAC or IP."""
        with self._lock:
            if self._closed:
                return {"status": "closed", "entries": []}
        if not isinstance(identifier, str) or not identifier.strip():
            return {"status": "ok", "entries": []}
        needle = identifier.strip()
        normalized_mac = DatabaseManager.normalize_mac(needle)
        max_entries = max(1, min(int(limit or 12), 20))
        entries: list[dict[str, object]] = []
        try:
            scans = self.database.scan_history(limit=20)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not read device history for %s.", needle)
            return {"status": "error", "message": str(exc), "entries": []}
        for scan in scans:
            scan_devices = scan.get("devices")
            if not isinstance(scan_devices, list):
                continue
            matched = None
            for dev in scan_devices:
                if not isinstance(dev, dict):
                    continue
                dev_mac = DatabaseManager.normalize_mac(dev.get("mac_address"))
                dev_ip = str(dev.get("ip_address") or "").strip()
                if normalized_mac and dev_mac == normalized_mac:
                    matched = dev
                    break
                if not normalized_mac and dev_ip == needle:
                    matched = dev
                    break
            if matched is None:
                continue
            entries.append(
                {
                    "scan_id": scan.get("scan_id"),
                    "timestamp": scan.get("timestamp") or scan.get("started_at") or "",
                    "avg_latency_ms": _metric_value(matched, "avg_latency_ms", "avg_latency", "latency_ms"),
                    "max_latency_ms": _metric_value(matched, "max_latency_ms", "max_latency"),
                    "packet_loss_pct": _metric_value(matched, "packet_loss_pct", "packet_loss"),
                    "status": str(matched.get("status") or ""),
                }
            )
            if len(entries) >= max_entries:
                break
        return {"status": "ok", "entries": entries}

    @staticmethod
    def _private_target(target: str) -> str:
        # Enforce the private IPv4 safety boundary on Live Watch, ping, and port scans at the bridge.
        if not isinstance(target, str) or not target.strip():
            raise ValueError("Choose a valid private IPv4 address.")
        cleaned = target.strip()
        matches = re.findall(r"(?<![\d.])((?:\d{1,3}\.){3}\d{1,3})(?![\d.])", cleaned)
        candidate = matches[-1] if matches else cleaned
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

    def _resolve_private_target(self, target: str) -> str:
        if isinstance(target, str) and target.strip().casefold() in {
            "gateway",
            "router",
            "main router",
            "default gateway",
        }:
            gateway_ip = str(self._current_network_info().get("gateway_ip") or "").strip()
            if not gateway_ip:
                raise ValueError("Main router gateway IP could not be detected yet.")
            return self._private_target(gateway_ip)
        return self._private_target(target)

    def start_live_watch(
        self, target: str, interval_sec: float = 1.0
    ) -> dict[str, object]:
        """Start a rolling ping monitor (1s or 2s interval) for a private LAN target."""
        try:
            address = self._resolve_private_target(target)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        parsed_interval = _number(interval_sec)
        resolved_interval = (
            2.0 if parsed_interval is not None and parsed_interval >= 1.5 else 1.0
        )
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            if self._live_watch_thread is not None and self._live_watch_thread.is_alive():
                return {"status": "already_running"}
            stop_event = threading.Event()
            epoch = self._reset_epoch
            self._live_watch_stop = stop_event
            worker = threading.Thread(
                target=self._live_watch_worker,
                args=(address, stop_event, resolved_interval, epoch),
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
        interval_sec: float = 1.0,
        epoch: int = 0,
    ) -> None:
        samples: deque[float | None] = deque(maxlen=90)
        maximums: deque[float | None] = deque(maxlen=90)
        timestamps: deque[str] = deque(maxlen=90)
        while not stop_event.is_set() and not self._is_stale_or_closed(epoch):
            cycle_started = time.monotonic()
            try:
                result = ping_metrics(address, count=1)
            except (OSError, ValueError, RuntimeError) as exc:
                logger.exception("Live Watch failed for %s.", address)
                if not self._is_stale_or_closed(epoch):
                    self._emit("blip:live-watch-error", {"target": address, "message": str(exc)})
                return
            if stop_event.is_set() or self._is_stale_or_closed(epoch):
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
            timestamps.append(datetime.now(timezone.utc).isoformat())
            valid = [sample for sample in samples if sample is not None]
            valid_maximums = [sample for sample in maximums if sample is not None]
            avg_ms = round(sum(valid) / len(valid), 2) if valid else None
            max_ms = round(max(valid_maximums), 2) if valid_maximums else None
            min_ms = round(min(valid), 2) if valid else None
            loss_pct = round(
                sum(sample is None for sample in samples) / len(samples) * 100,
                2,
            )
            self._emit(
                "blip:live-watch-tick",
                {
                    "target": address,
                    "interval_sec": interval_sec,
                    "sample": samples[-1],
                    "samples": list(samples),
                    "timestamps": list(timestamps),
                    "average_latency_ms": avg_ms,
                    "avg_ms": avg_ms,
                    "max_latency_ms": max_ms,
                    "max_ms": max_ms,
                    "min_latency_ms": min_ms,
                    "min_ms": min_ms,
                    "packet_loss_pct": loss_pct,
                    "loss_pct": loss_pct,
                },
            )
            stop_event.wait(max(0.0, interval_sec - (time.monotonic() - cycle_started)))

    def ping_single_device(self, ip: str) -> dict[str, object]:
        """Run a one-off multi-ping check against a private IPv4 address."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        try:
            address = self._resolve_private_target(ip)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        try:
            result = ping_metrics(address, count=4)
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Single-device ping failed for %s.", address)
            return {"status": "error", "message": str(exc)}
        avg_ms = _metric_value(result, "avg_latency_ms", "avg_latency")
        max_ms = _metric_value(result, "max_latency_ms", "max_latency")
        loss_pct = _metric_value(result, "packet_loss_pct", "packet_loss")
        resolved_loss = 100.0 if loss_pct is None and avg_ms is None else (loss_pct or 0.0)
        host_status = classify_status(avg_ms, resolved_loss)
        reachable = avg_ms is not None and resolved_loss < 100.0
        payload: dict[str, object] = {
            "status": "ok",
            "ip_address": address,
            "avg_latency_ms": avg_ms,
            "max_latency_ms": max_ms,
            "packet_loss_pct": resolved_loss,
            "host_status": host_status,
            "reachable": reachable,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if not reachable:
            payload["message"] = f"{address} did not respond (100% packet loss)."
        return payload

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

    def rescan_all_ports(self, device_ip: str | None = None) -> dict[str, object]:
        """Re-scan open TCP ports across all reachable devices (or one filtered device)."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            epoch = self._reset_epoch

        target: str | None = None
        if isinstance(device_ip, str) and device_ip.strip():
            try:
                target = self._resolve_private_target(device_ip)
            except ValueError as exc:
                return {"status": "error", "message": str(exc)}

        try:
            latest = self.database.latest_scan()
            if not latest or not isinstance(latest.get("devices"), list):
                return {
                    "status": "empty",
                    "message": "Run a network scan first to discover devices.",
                }

            scan_key = latest.get("scan_id") or latest.get("id")
            if target is not None:
                ports = scan_ports(target)
                scanned_map = {target: sorted(set(ports))}
            else:
                scan_targets = [dict(dev) for dev in latest["devices"] if isinstance(dev, dict)]
                scanned_map = scan_all_device_ports(scan_targets)

            if self._is_stale_or_closed(epoch):
                return {"status": "closed"}

            self.database.update_scan_device_ports(scanned_map, scan_id=scan_key)
            state = self._synced_state_snapshot(sync_db_score=True)
            if not self._is_stale_or_closed(epoch):
                self._emit(
                    "blip:ports-rescan-complete",
                    {
                        "device_ip": target,
                        "scanned_ports": scanned_map,
                        "scanned_count": len(scanned_map),
                        "state": state,
                    },
                )
            return {
                "status": "ok",
                "device_ip": target,
                "scanned_ports": scanned_map,
                "scanned_count": len(scanned_map),
                **state,
            }
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Multi-device port rescan failed.")
            return {"status": "error", "message": str(exc)}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        """Scan common ports on a private IPv4 device in a tracked daemon worker."""
        try:
            target = self._private_target(ip)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            self._port_scan_threads = [t for t in self._port_scan_threads if t.is_alive()]
            epoch = self._reset_epoch
            worker = threading.Thread(
                target=self._port_scan_worker,
                args=(target, epoch),
                name=f"blip-port-scan-{target}",
                daemon=True,
            )
            self._port_scan_threads.append(worker)
            worker.start()
        return {"status": "started", "target": target}

    def _port_scan_worker(self, target: str, epoch: int) -> None:
        try:
            ports = scan_ports(target)
            if self._is_stale_or_closed(epoch):
                return
            self.database.update_device_open_ports(target, ports)
            if self._is_stale_or_closed(epoch):
                return
            state = self._synced_state_snapshot(sync_db_score=True)
            if not self._is_stale_or_closed(epoch):
                self._emit(
                    "blip:port-scan-complete",
                    {"ip_address": target, "open_ports": ports, "state": state},
                )
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Port scan failed for %s.", target)
            if not self._is_stale_or_closed(epoch):
                self._emit(
                    "blip:port-scan-error",
                    {"ip_address": target, "message": str(exc)},
                )

    def mark_finding_expected(
        self, finding_key: str, expected: bool = True
    ) -> dict[str, object]:
        """Persist whether a security finding is expected and return synced ground-truth state."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        try:
            updated = self.database.set_finding_expected(
                finding_key, expected=bool(expected)
            )
            state = self._synced_state_snapshot(sync_db_score=True)
            return {
                "status": "ok",
                "finding_key": str(finding_key).strip(),
                "expected": bool(expected),
                "expected_findings": updated,
                "state": state,
            }
        except (ValueError, sqlite3.Error) as exc:
            logger.exception("Could not update expected finding %s.", finding_key)
            return {"status": "error", "message": str(exc)}

    def recheck_device_port(self, ip: str, port: int) -> dict[str, object]:
        """Re-probe one TCP port, persist updated ports to SQLite, and return synced state."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
        try:
            target = self._private_target(ip)
            port_num = int(port)
            if not 1 <= port_num <= 65535:
                raise ValueError("Port number must be between 1 and 65535.")
            open_ports = scan_ports(target, ports=[port_num])
            is_open = port_num in open_ports

            latest = self.database.latest_scan()
            current_ports: list[int] = []
            if latest and isinstance(latest.get("devices"), list):
                for dev in latest["devices"]:
                    if isinstance(dev, dict) and dev.get("ip_address") == target:
                        current_ports = _normalize_ports(dev.get("open_ports"))
                        break
            else:
                with self._lock:
                    if self._latest_scan and isinstance(self._latest_scan.get("devices"), list):
                        for dev in self._latest_scan["devices"]:
                            if isinstance(dev, dict) and dev.get("ip_address") == target:
                                current_ports = _normalize_ports(dev.get("open_ports"))
                                break
            if is_open and port_num not in current_ports:
                current_ports.append(port_num)
            elif not is_open and port_num in current_ports:
                current_ports = [p for p in current_ports if p != port_num]
            updated_ports = sorted(set(current_ports))
            self.database.update_device_open_ports(target, updated_ports)
            state = self._synced_state_snapshot(sync_db_score=True)
            return {
                "status": "ok",
                "ip_address": target,
                "port": port_num,
                "is_open": is_open,
                "open_ports": updated_ports,
                "state": state,
            }
        except (OSError, ValueError, TypeError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Single port re-check failed for %s:%s.", ip, port)
            return {"status": "error", "message": str(exc)}

    def _report_snapshot(
        self,
        scan_id: str | int | None = None,
    ) -> tuple[
        list[dict[str, object]],
        dict[str, object],
        dict[str, object],
        dict[str, object],
        dict[str, object] | None,
        list[str],
        dict[str, object] | None,
    ]:
        requested_id = str(scan_id).strip() if scan_id is not None else ""
        target_scan = (
            self.database.get_scan_by_id(requested_id)
            if requested_id
            else self.database.latest_scan()
        )
        if requested_id and target_scan is None:
            raise ValueError(f"Scan '{requested_id}' was not found.")
        nicknames = self.database.get_nicknames()
        vendor_overrides = self.database.get_vendor_overrides()
        expected_findings = self.database.get_expected_findings()
        devices = self._json_devices(
            target_scan.get("devices", []) if target_scan else [],
            nicknames,
            vendor_overrides,
        )
        metadata = dict(target_scan or {})
        metadata.pop("devices", None)
        network_info: dict[str, object] = dict(self._current_network_info(target_scan))
        if target_scan and target_scan.get("subnet"):
            network_info.setdefault("subnet", target_scan["subnet"])
        previous = (
            self.database.get_previous_scan_for(metadata) if metadata else None
        )
        with self._lock:
            last_troubleshoot = dict(self._last_troubleshoot) if self._last_troubleshoot else {}
        wan_status = _wan_status_from_scan(
            target_scan,
            last_troubleshoot if not requested_id else None,
        )
        return (
            devices,
            metadata,
            network_info,
            last_troubleshoot,
            previous,
            expected_findings,
            wan_status,
        )

    def get_scan_report(
        self, scan_id: str | int | None = None
    ) -> dict[str, object]:
        """Return canonical report data and delta comparison for a selected or latest scan."""
        try:
            (
                devices,
                metadata,
                network_info,
                _,
                previous,
                expected_findings,
                wan_status,
            ) = self._report_snapshot(scan_id=scan_id)
            if not metadata:
                return {"status": "empty", "scan": None}
            ground_truth = evaluate_scan_ground_truth(
                devices,
                previous_summary=previous,
                expected_findings=expected_findings,
                wan_status=wan_status,
            )
            action_plan = ground_truth["action_plan"]
            summary = ground_truth["summary"]
            stats = {
                "average_latency_ms": summary["avg_latency_ms"],
                "max_latency_ms": summary["max_latency_ms"],
                "average_packet_loss": summary["packet_loss_pct"],
                "risk_count": summary["risk_count"],
                "device_count": summary["device_count"],
            }
            comparison = self._build_scan_comparison(
                metadata, devices, ground_truth, previous
            )
            return {
                "status": "ok",
                "scan": {
                    **metadata,
                    "devices": devices,
                    "radar_axes": ground_truth["radar_axes"],
                    "health_label": ground_truth["health"]["label"],
                    "health_tone": ground_truth["health"]["tone"],
                },
                "stats": stats,
                "action_plan": action_plan,
                "radar_axes": ground_truth["radar_axes"],
                "radar_details": ground_truth["radar_details"],
                "wan_status": ground_truth["wan_status"],
                "security_findings": ground_truth["security_findings"],
                "comparison": comparison,
                "network_info": network_info,
            }
        except (ValueError, RuntimeError, sqlite3.Error) as exc:
            logger.exception("Could not load report for scan %s.", scan_id)
            return {"status": "error", "message": str(exc)}

    def _export_report(
        self, extension: str, scan_id: str | int | None = None
    ) -> dict[str, object]:
        try:
            from blip.gui.web_window import save_file_dialog

            dialog_result = save_file_dialog(extension)
            if dialog_result["status"] != "selected":
                return dialog_result
            destination = str(dialog_result["path"])
            (
                devices,
                metadata,
                network_info,
                troubleshoot,
                previous,
                expected_findings,
                wan_status,
            ) = self._report_snapshot(scan_id=scan_id)
            ground_truth = evaluate_scan_ground_truth(
                devices,
                previous_summary=previous,
                expected_findings=expected_findings,
                wan_status=wan_status,
            )
            action_plan = ground_truth["action_plan"]
            stats = {
                "average_latency_ms": ground_truth["summary"]["avg_latency_ms"],
                "max_latency_ms": ground_truth["summary"]["max_latency_ms"],
                "average_packet_loss": ground_truth["summary"]["packet_loss_pct"],
            }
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

    def export_html(self, scan_id: str | int | None = None) -> dict[str, object]:
        """Open a save dialog and generate an HTML report."""
        return self._export_report("html", scan_id=scan_id)

    def export_pdf(self, scan_id: str | int | None = None) -> dict[str, object]:
        """Open a save dialog and generate a PDF report."""
        return self._export_report("pdf", scan_id=scan_id)

    @staticmethod
    def _copy_to_clipboard(text: str) -> None:
        if os.name == "nt":
            try:
                subprocess.run(
                    ["clip"],
                    input=text,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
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

    def copy_support_summary(
        self, scan_id: str | int | None = None
    ) -> dict[str, object]:
        """Copy the generated support summary and return it for the web UI."""
        try:
            (
                devices,
                metadata,
                network_info,
                troubleshoot,
                previous,
                expected_findings,
                wan_status,
            ) = self._report_snapshot(scan_id=scan_id)
            action_plan = generate_action_plan(
                devices,
                previous,
                expected_findings=expected_findings,
                wan_status=wan_status,
            )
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

    def clear_results(self) -> dict[str, object]:
        """Cancel/join in-flight workers, advance reset epoch, and clear all saved data."""
        with self._lock:
            if self._closed:
                return {"status": "closed"}
            self._reset_epoch += 1
            if self._scan_cancel is not None:
                self._scan_cancel.set()
            if self._live_watch_stop is not None:
                self._live_watch_stop.set()
            self._latest_scan = None
            self._last_troubleshoot = {}
            self._network_info = {}
            workers = [
                worker
                for worker in (
                    self._scan_thread,
                    self._live_watch_thread,
                    self._troubleshoot_thread,
                    *self._port_scan_threads,
                )
                if worker is not None and worker.is_alive()
            ]
        current_thread = threading.current_thread()
        for worker in workers:
            if worker is not current_thread:
                worker.join(timeout=2.0)
        with self._lock:
            self._port_scan_threads = [t for t in self._port_scan_threads if t.is_alive()]
        try:
            self.database.clear_all_data()
            return {"status": "cleared", "state": self.get_initial_state()}
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.exception("Could not clear saved results.")
            return {"status": "error", "message": str(exc)}

    def shutdown(self) -> None:
        """Signal all active background workers to stop and join them cleanly."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._reset_epoch += 1
            if self._scan_cancel is not None:
                self._scan_cancel.set()
            if self._live_watch_stop is not None:
                self._live_watch_stop.set()
            workers = [
                worker
                for worker in (
                    self._scan_thread,
                    self._live_watch_thread,
                    self._troubleshoot_thread,
                    *self._port_scan_threads,
                )
                if worker is not None
            ]
        current_thread = threading.current_thread()
        for worker in workers:
            if worker is not current_thread:
                worker.join(timeout=1.0)


_CONTROLLER_LOCK = threading.Lock()
# Keep locks, SQLite handles, and threads out of BlipWebApi so pywebview never serializes internal state.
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

    def set_device_vendor(self, mac: str, vendor: str) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.set_device_vendor(mac, vendor)
            if controller
            else {"status": "closed"}
        )

    def get_device_history(self, identifier: str, limit: int = 12) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.get_device_history(identifier, limit=limit)
            if controller
            else {"status": "closed", "entries": []}
        )

    def start_live_watch(
        self, target: str, interval_sec: float = 1.0
    ) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.start_live_watch(target, interval_sec=interval_sec)
            if controller
            else {"status": "closed"}
        )

    def stop_live_watch(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.stop_live_watch() if controller else {"status": "closed"}

    def ping_single_device(self, ip: str) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.ping_single_device(ip) if controller else {"status": "closed"}

    def scan_device_ports(self, ip: str) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.scan_device_ports(ip) if controller else {"status": "closed"}

    def rescan_all_ports(self, device_ip: str | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.rescan_all_ports(device_ip=device_ip)
            if controller
            else {"status": "closed"}
        )

    def get_scan_report(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.get_scan_report(scan_id=scan_id)
            if controller
            else {"status": "closed"}
        )

    def mark_finding_expected(
        self, finding_key: str, expected: bool = True
    ) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.mark_finding_expected(finding_key, expected=expected)
            if controller
            else {"status": "closed"}
        )

    def recheck_device_port(self, ip: str, port: int) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.recheck_device_port(ip, port)
            if controller
            else {"status": "closed"}
        )

    def export_html(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_html(scan_id=scan_id) if controller else {"status": "closed"}

    def export_pdf(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.export_pdf(scan_id=scan_id) if controller else {"status": "closed"}

    def copy_support_summary(self, scan_id: str | int | None = None) -> dict[str, object]:
        controller = _controller_for(self)
        return (
            controller.copy_support_summary(scan_id=scan_id)
            if controller
            else {"status": "closed", "text": ""}
        )

    def clear_results(self) -> dict[str, object]:
        controller = _controller_for(self)
        return controller.clear_results() if controller else {"status": "closed"}

    def shutdown(self) -> None:
        controller = _controller_for(self)
        if controller is None:
            return
        controller.shutdown()
        with _CONTROLLER_LOCK:
            _CONTROLLERS.pop(self._controller_id, None)
