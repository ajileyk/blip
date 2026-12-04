"""Local-network detection, discovery, ping, and port-scanning helpers."""

from __future__ import annotations

import ipaddress
import logging
import re
import socket
import subprocess
import threading
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Callable, Optional

from .oui_lookup import lookup_vendor, lookup_vendor_info

logger = logging.getLogger(__name__)
_GATEWAY_PROBE_STATE = threading.local()

try:
    import psutil
except ImportError:  # pragma: no cover - requirements install psutil
    psutil = None

try:
    from icmplib import ping as icmp_ping
except ImportError:  # pragma: no cover - requirements install icmplib
    icmp_ping = None


@dataclass(frozen=True)
class NetworkInfo:
    """Basic information about the active IPv4 interface."""

    ip_address: str
    subnet: str
    interface: str = "unknown"
    subnet_mask: str = "255.255.255.0"

    @property
    def network(self) -> ipaddress.IPv4Network:
        return ipaddress.ip_network(self.subnet)


_VIRTUAL_INTERFACE_KEYWORDS = (
    "radmin",
    "vpn",
    "virtual",
    "hamachi",
    "tailscale",
    "zerotier",
    "wireguard",
    "openvpn",
    "vethernet",
    "hyper-v",
    "wsl",
    "vmware",
    "virtualbox",
    "docker",
    "bluetooth",
    "loopback",
)


def is_virtual_interface(interface_name: str) -> bool:
    """Return True when an interface name belongs to a virtual, VPN, or tunnel adapter."""
    lowered = str(interface_name or "").casefold()
    return any(keyword in lowered for keyword in _VIRTUAL_INTERFACE_KEYWORDS)


def _is_private_network(network: ipaddress.IPv4Network) -> bool:
    return (
        network.is_private
        and not network.is_loopback
        and not network.is_link_local
        and not network.is_unspecified
        and not network.is_multicast
    )


def _private_ipv4_address(address: str) -> ipaddress.IPv4Address | None:
    """Return a usable private IPv4 address, rejecting loopback, link-local, unspecified, and multicast."""
    try:
        candidate = ipaddress.ip_address(address)
    except ValueError:
        return None
    if (
        isinstance(candidate, ipaddress.IPv4Address)
        and candidate.is_private
        and not candidate.is_loopback
        and not candidate.is_link_local
        and not candidate.is_unspecified
        and not candidate.is_multicast
    ):
        return candidate
    return None


def validate_scan_network(network: str) -> ipaddress.IPv4Network:
    """Validate that a requested scan is an IPv4 private/local subnet."""
    # Enforce a strict private-IPv4 boundary so discovery never targets public networks.
    try:
        parsed = ipaddress.ip_network(network, strict=False)
    except ValueError as exc:
        raise ValueError(f"Invalid IPv4 network: {network}") from exc
    if not isinstance(parsed, ipaddress.IPv4Network) or not _is_private_network(parsed):
        raise ValueError("BLIP scans are restricted to private IPv4 subnets.")
    return parsed


def get_local_network_info() -> NetworkInfo:
    """Detect the active IPv4 address, netmask, interface, and CIDR network."""

    def route_local_ip(destination: str) -> str | None:
        """Resolve the private source address selected by an OS route."""
        try:
            # A UDP connect selects the OS route without sending a packet.
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect((destination, 80))
                address = sock.getsockname()[0]
        except OSError:
            return None
        candidate = _private_ipv4_address(address)
        return str(candidate) if candidate is not None else None

    route_ip = route_local_ip("1.1.1.1")
    if route_ip is None and not getattr(_GATEWAY_PROBE_STATE, "active", False):
        from .troubleshooter import get_default_gateway

        _GATEWAY_PROBE_STATE.active = True
        try:
            gateway = get_default_gateway()
        finally:
            _GATEWAY_PROBE_STATE.active = False
        if gateway is not None:
            route_ip = route_local_ip(gateway)

    detected_ip = ""
    interface = "unknown"
    subnet_mask = "255.255.255.0"
    if psutil is not None:
        interface_stats = psutil.net_if_stats()
        candidates: list[tuple[bool, bool, str, str, str]] = []
        for name, addresses in psutil.net_if_addrs().items():
            interface_status = interface_stats.get(name)
            if interface_status is None or not interface_status.isup:
                continue
            for address in addresses:
                if address.family != socket.AF_INET:
                    continue
                candidate = _private_ipv4_address(address.address)
                if candidate is None:
                    continue
                # Prefer real Wi-Fi/Ethernet NICs over VPN or VM tunnels, even when a VPN owns the default route.
                is_virtual = is_virtual_interface(name)
                candidates.append(
                    (
                        is_virtual,
                        str(candidate) != route_ip,
                        name,
                        str(candidate),
                        address.netmask or subnet_mask,
                    )
                )
        if candidates:
            _, _, interface, detected_ip, subnet_mask = min(candidates)
    if not detected_ip:
        detected_ip = route_ip or ""
        if not detected_ip:
            try:
                candidate = _private_ipv4_address(socket.gethostbyname(socket.gethostname()))
                detected_ip = str(candidate) if candidate is not None else ""
            except OSError:
                detected_ip = ""
        if not detected_ip:
            detected_ip = "127.0.0.1"
    network = ipaddress.ip_network(f"{detected_ip}/{subnet_mask}", strict=False)
    return NetworkInfo(detected_ip, str(network), interface, subnet_mask)


def _ping_with_subprocess(ip_address: str, timeout: float) -> Optional[float]:
    command = ["ping", "-n", "1", "-w", str(max(1, int(timeout * 1000))), ip_address]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=timeout + 1,
            # Suppress console flashes per host when falling back to ping.exe in GUI mode.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    stdout = result.stdout or ""
    lowered = stdout.casefold()
    if "unreachable" in lowered or "timed out" in lowered or "100% loss" in lowered:
        return None
    match = re.search(
        r"time\s*[=<]\s*(\d+(?:[.,]\d+)?)\s*ms",
        stdout,
        re.IGNORECASE,
    )
    if match is None:
        match = re.search(
            r"[=<]\s*(\d+(?:[.,]\d+)?)\s*ms",
            stdout,
            re.IGNORECASE,
        )
    if match is not None:
        return float(match.group(1).replace(",", "."))
    if re.search(r"<\s*1\s*ms", stdout, re.IGNORECASE):
        return 1.0
    return None


def ping_host(ip_address: str, timeout: float = 1.0) -> Optional[float]:
    """Ping one IPv4 host and return latency in milliseconds, if reachable."""
    try:
        ipaddress.ip_address(ip_address)
    except ValueError:
        return None
    if icmp_ping is not None:
        try:
            # Prefer unprivileged ICMP (no Admin required); fall back to ping.exe if Windows blocks sockets.
            result = icmp_ping(ip_address, count=1, timeout=timeout, privileged=False)
            return float(result.avg_rtt) if result.is_alive else None
        except (OSError, PermissionError, RuntimeError):
            pass
    return _ping_with_subprocess(ip_address, timeout)


def ping_metrics(ip_address: str, count: int = 4, timeout: float = 1.0) -> dict[str, object]:
    """Return structured latency and packet-loss metrics for one host."""
    count = max(1, min(int(count), 20))
    samples = [ping_host(ip_address, timeout) for _ in range(count)]
    successful = [sample for sample in samples if sample is not None]
    loss = ((count - len(successful)) / count) * 100
    return {
        "ip_address": ip_address,
        "avg_latency_ms": round(sum(successful) / len(successful), 2) if successful else None,
        "max_latency_ms": round(max(successful), 2) if successful else None,
        "packet_loss_pct": round(loss, 2),
        "status": "Unreachable" if not successful else "Healthy",
    }


def arp_lookup() -> dict[str, str]:
    """Parse Windows ``arp -a`` output into IPv4-to-MAC mappings."""
    try:
        output = (
            subprocess.run(
                ["arp", "-a"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout
            or ""
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    mapping: dict[str, str] = {}
    pattern = re.compile(
        r"(?P<ip>\d{1,3}(?:\.\d{1,3}){3})\s+"
        r"(?P<mac>[0-9a-f]{2}(?:[-:][0-9a-f]{2}){5})",
        re.IGNORECASE,
    )
    for match in pattern.finditer(output):
        mac = match.group("mac").replace("-", ":").upper()
        if lookup_vendor_info(mac)["source"] == "multicast":
            continue
        mapping[match.group("ip")] = mac
    return mapping


def _local_mac_addresses() -> dict[str, str]:
    """Map active local interface IPv4 addresses to their hardware MACs via psutil."""
    if psutil is None:
        return {}
    af_link = getattr(psutil, "AF_LINK", None)
    if af_link is None:
        return {}
    mapping: dict[str, str] = {}
    mac_pattern = re.compile(r"^[0-9A-F]{2}(?::[0-9A-F]{2}){5}$")
    interface_stats = psutil.net_if_stats()
    for iface, addresses in psutil.net_if_addrs().items():
        status = interface_stats.get(iface)
        if status is not None and not status.isup:
            continue
        ipv4s: list[str] = []
        mac_found = ""
        for addr in addresses:
            if addr.family == socket.AF_INET and _private_ipv4_address(str(addr.address)):
                ipv4s.append(str(addr.address))
            elif addr.family == af_link and addr.address:
                candidate = str(addr.address).strip().upper().replace("-", ":")
                if mac_pattern.fullmatch(candidate) and candidate != "00:00:00:00:00:00":
                    mac_found = candidate
        if mac_found:
            for ip in ipv4s:
                mapping[ip] = mac_found
    return mapping


def _hostname(ip_address: str) -> str:
    try:
        return socket.gethostbyaddr(ip_address)[0]
    except (OSError, socket.herror, socket.gaierror):
        return "Unknown"


def discover_devices(
    network: str,
    max_workers: int = 64,
    progress_cb: Callable[[int, int, int], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> list[dict[str, object]]:
    """Discover responding hosts on a private subnet with metrics and identities."""
    parsed = validate_scan_network(network)
    addresses = [str(address) for address in parsed.hosts()]
    # arp -a omits This PC's own MAC address, so seed from psutil interface links first.
    arp = {**_local_mac_addresses(), **arp_lookup()}
    devices: list[dict[str, object]] = []
    workers = min(max(1, max_workers), max(1, len(addresses)))
    if not addresses:
        return devices

    from .troubleshooter import get_default_gateway

    local_ip = get_local_network_info().ip_address
    gateway = get_default_gateway()
    executor = ThreadPoolExecutor(max_workers=workers)
    futures: dict[Future[dict[str, object]], str] = {}
    address_iter = iter(addresses)
    completed = 0
    cancelled = False

    def submit_next() -> bool:
        if cancel_event is not None and cancel_event.is_set():
            return False
        try:
            address = next(address_iter)
        except StopIteration:
            return False
        future = executor.submit(ping_metrics, address, 1, 1.0)
        futures[future] = address
        return True

    try:
        for _ in range(workers):
            if not submit_next():
                break
        while futures:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            finished, _ = wait(futures, timeout=0.1, return_when=FIRST_COMPLETED)
            for future in finished:
                address = futures.pop(future)
                metrics = future.result()
                completed += 1
                if metrics["packet_loss_pct"] != 100:
                    mac_address = arp.get(address, "Unknown")
                    device_role = (
                        "This PC"
                        if address == local_ip
                        else "Main Router"
                        if gateway is not None and address == gateway
                        else "Local Device"
                    )
                    vendor_info = lookup_vendor_info(mac_address)
                    metrics.update(
                        {
                            "ip_address": address,
                            "mac_address": mac_address,
                            "hostname": _hostname(address),
                            "latency_ms": metrics["avg_latency_ms"],
                            "packet_loss": metrics["packet_loss_pct"],
                            "vendor": str(vendor_info["vendor"] or "Unknown Vendor"),
                            "vendor_source": str(vendor_info["source"]),
                            "randomized_mac": bool(vendor_info["randomized"]),
                            "device_role": device_role,
                        }
                    )
                    devices.append(metrics)
                if progress_cb is not None:
                    try:
                        progress_cb(completed, len(addresses), len(devices))
                    except RuntimeError:
                        logger.exception("Device scan progress callback failed")
                submit_next()
    finally:
        if cancelled:
            for future in futures:
                future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
        else:
            executor.shutdown(wait=True)
    if not cancelled and any(device.get("mac_address") == "Unknown" for device in devices):
        # Pinging wakes Windows' ARP cache mid-sweep; re-read once to resolve newly discovered MACs.
        refreshed_arp = {**_local_mac_addresses(), **arp_lookup()}
        for device in devices:
            if device.get("mac_address") == "Unknown":
                mac_address = refreshed_arp.get(str(device.get("ip_address") or ""), "Unknown")
                if mac_address != "Unknown":
                    vendor_info = lookup_vendor_info(mac_address)
                    device["mac_address"] = mac_address
                    device["vendor"] = str(vendor_info["vendor"] or "Unknown Vendor")
                    device["vendor_source"] = str(vendor_info["source"])
                    device["randomized_mac"] = bool(vendor_info["randomized"])
    return sorted(devices, key=lambda device: str(device["ip_address"]))


def scan_ports(
    ip_address: str,
    ports: list[int] | None = None,
    timeout: float = 0.5,
    max_workers: int = 16,
) -> list[int]:
    """Return common TCP ports accepting connections on a private host."""
    # Reject loopback, APIPA, multicast, and public targets before opening TCP sockets.
    try:
        address = ipaddress.ip_address(ip_address)
    except ValueError as exc:
        raise ValueError(f"Invalid IP address: {ip_address}") from exc
    if (
        not isinstance(address, ipaddress.IPv4Address)
        or not address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
        or address.is_multicast
    ):
        raise ValueError("Port scans are restricted to private IPv4 hosts.")
    selected_ports = ports or [21, 22, 23, 53, 80, 135, 139, 443, 445, 3389, 8080]

    def check(port: int) -> int | None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            return port if sock.connect_ex((ip_address, port)) == 0 else None

    with ThreadPoolExecutor(max_workers=min(max_workers, len(selected_ports))) as executor:
        found = [result for result in executor.map(check, selected_ports) if result is not None]
    return sorted(found)


def scan_all_device_ports(
    devices: list[dict[str, object]],
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int, int, str], None] | None = None,
    timeout: float = 0.45,
    max_workers: int = 8,
) -> dict[str, list[int]]:
    """Concurrently scan common TCP ports across reachable private devices."""
    targets: list[tuple[dict[str, object], str]] = []
    for device in devices:
        if not isinstance(device, dict):
            continue
        raw_status = str(device.get("status") or "").strip().lower()
        raw_loss = device.get("packet_loss_pct", device.get("packet_loss"))
        loss_unreachable = False
        if raw_loss is not None and not isinstance(raw_loss, bool):
            try:
                loss_unreachable = float(raw_loss) >= 100.0
            except (TypeError, ValueError):
                loss_unreachable = False
        if device.get("host_up") is False or raw_status == "unreachable" or loss_unreachable:
            device.setdefault("open_ports", [])
            continue
        ip_address = str(device.get("ip_address") or "").strip()
        if not ip_address:
            device.setdefault("open_ports", [])
            continue
        targets.append((device, ip_address))

    if not targets or (cancel_event is not None and cancel_event.is_set()):
        return {}

    results: dict[str, list[int]] = {}
    total = len(targets)
    completed = 0
    workers = min(max(1, max_workers), total)
    target_iter = iter(targets)
    executor = ThreadPoolExecutor(max_workers=workers)
    futures: dict[Future[list[int]], tuple[dict[str, object], str]] = {}
    cancelled = False

    def _scan_one(ip: str) -> list[int]:
        try:
            return scan_ports(ip, timeout=timeout)
        except (OSError, ValueError):
            return []

    def submit_next() -> bool:
        if cancel_event is not None and cancel_event.is_set():
            return False
        try:
            item = next(target_iter)
        except StopIteration:
            return False
        future = executor.submit(_scan_one, item[1])
        futures[future] = item
        return True

    try:
        for _ in range(workers):
            if not submit_next():
                break
        while futures:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            finished, _ = wait(futures, timeout=0.1, return_when=FIRST_COMPLETED)
            for future in finished:
                device, ip_address = futures.pop(future)
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    continue
                ports = sorted(future.result())
                device["open_ports"] = ports
                results[ip_address] = ports
                completed += 1
                if progress_cb is not None:
                    try:
                        progress_cb(completed, total, ip_address)
                    except RuntimeError:
                        logger.exception("Port sweep progress callback failed")
                submit_next()
    finally:
        if cancelled:
            for future in futures:
                future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
        else:
            executor.shutdown(wait=True)

    return results
