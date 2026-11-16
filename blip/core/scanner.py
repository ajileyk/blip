"""Network discovery helpers used by the BLIP dashboard."""

from __future__ import annotations

import ipaddress
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Optional

try:
    import psutil
except ImportError:  # pragma: no cover - requirements install psutil
    psutil = None


@dataclass(frozen=True)
class NetworkInfo:
    """Basic information about the host's active network."""

    ip_address: str
    subnet: str
    interface: str = "unknown"


def get_local_network_info() -> NetworkInfo:
    """Return the host IP and a best-effort local subnet."""
    ip_address = "127.0.0.1"
    interface = "unknown"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip_address = sock.getsockname()[0]
    except OSError:
        ip_address = socket.gethostbyname(socket.gethostname())

    prefix_length = 24
    if psutil is not None:
        for name, addresses in psutil.net_if_addrs().items():
            for address in addresses:
                if address.family == socket.AF_INET and address.address == ip_address:
                    interface = name
                    if address.netmask:
                        prefix_length = ipaddress.IPv4Network(
                            f"0.0.0.0/{address.netmask}"
                        ).prefixlen
    network = ipaddress.ip_network(f"{ip_address}/{prefix_length}", strict=False)
    return NetworkInfo(ip_address, str(network), interface)


def ping_host(ip_address: str, timeout: int = 1) -> Optional[float]:
    """Ping an IPv4 address and return latency in milliseconds if successful."""
    command = ["ping", "-n", "1", "-w", str(timeout * 1000), ip_address]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError:
        return None
    if result.returncode != 0:
        return None
    # TODO: Parse the platform-specific ping output for the exact latency.
    return 0.0


def arp_lookup() -> dict[str, str]:
    """Return IPv4-to-MAC mappings from the system ARP table."""
    try:
        output = subprocess.run(
            ["arp", "-a"], capture_output=True, text=True, check=False
        ).stdout
    except OSError:
        return {}
    # TODO: Parse Windows and Unix ARP formats into a consistent mapping.
    return {line.strip(): "" for line in output.splitlines() if line.strip()}


def discover_devices(network: str, max_workers: int = 32) -> list[dict[str, object]]:
    """Ping hosts in a network concurrently and return responding devices."""
    addresses = [str(address) for address in ipaddress.ip_network(network).hosts()]
    devices: list[dict[str, object]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(ping_host, address): address for address in addresses}
        for future in as_completed(futures):
            address = futures[future]
            latency = future.result()
            if latency is not None:
                devices.append(
                    {
                        "ip_address": address,
                        "mac_address": arp_lookup().get(address, ""),
                        "hostname": socket.getfqdn(address),
                        "latency_ms": latency,
                    }
                )
    return devices
