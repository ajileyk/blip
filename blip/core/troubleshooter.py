"""Local adapter, gateway, and fixed-endpoint connectivity diagnostics."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
import ipaddress
import re
import socket
import subprocess

from .scanner import get_local_network_info, is_virtual_interface, ping_metrics

try:
    import psutil
except ImportError:  # pragma: no cover - requirements install psutil
    psutil = None


_IPV4_PATTERN = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")


def get_default_gateway() -> str | None:
    """Read the Windows default route without opening a console window."""
    # Parse native Windows routing and ipconfig output to avoid C/Npcap dependencies like netifaces.
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["route", "print", "-4"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=5,
            creationflags=creationflags,
        )
    except (OSError, subprocess.SubprocessError):
        result = None
    if result is not None and isinstance(result.stdout, str):
        for line in result.stdout.splitlines():
            fields = line.split()
            if len(fields) < 3 or fields[0:2] != ["0.0.0.0", "0.0.0.0"]:
                continue
            try:
                gateway = ipaddress.ip_address(fields[2])
            except ValueError:
                continue
            if isinstance(gateway, ipaddress.IPv4Address) and not gateway.is_unspecified:
                return str(gateway)

    try:
        result = subprocess.run(
            ["ipconfig"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=5,
            creationflags=creationflags,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if not isinstance(result.stdout, str):
        return None
    for match in re.finditer(r"Default Gateway[^:\r\n]*:\s*([^\r\n]*)", result.stdout, re.I):
        candidates = [match.group(1)]
        candidates.extend(
            line.strip()
            for line in result.stdout[match.end():].splitlines()[:1]
            if line.strip()
        )
        for candidate in candidates:
            address_match = _IPV4_PATTERN.search(candidate)
            if address_match is None:
                continue
            try:
                gateway = ipaddress.ip_address(address_match.group())
            except ValueError:
                continue
            if isinstance(gateway, ipaddress.IPv4Address) and not gateway.is_unspecified:
                return str(gateway)
    return None


def _check_adapter() -> dict[str, object]:
    """Check that an up physical interface has a usable local IPv4 address."""
    if psutil is not None:
        stats = psutil.net_if_stats()
        addresses = psutil.net_if_addrs()
        for name, interface in stats.items():
            if not interface.isup or is_virtual_interface(name):
                continue
            for address in addresses.get(name, []):
                if address.family != socket.AF_INET:
                    continue
                try:
                    parsed = ipaddress.ip_address(address.address)
                except ValueError:
                    continue
                if (
                    isinstance(parsed, ipaddress.IPv4Address)
                    and not parsed.is_loopback
                    and not parsed.is_link_local
                    and not parsed.is_unspecified
                    and not parsed.is_multicast
                ):
                    return {
                        "connected": True,
                        "interface": name,
                        "ip_address": str(parsed),
                    }
        return {
            "connected": False,
            "interface": None,
            "ip_address": None,
        }

    info = get_local_network_info()
    if is_virtual_interface(info.interface):
        return {
            "connected": False,
            "interface": None,
            "ip_address": None,
        }
    try:
        address = ipaddress.ip_address(info.ip_address)
    except ValueError:
        address = None
    connected = (
        isinstance(address, ipaddress.IPv4Address)
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_unspecified
        and not address.is_multicast
    )
    return {
        "connected": connected,
        "interface": info.interface if connected else None,
        "ip_address": info.ip_address if connected else None,
    }


def _resolve_dns_bounded(hostname: str, timeout: float = 0.75) -> tuple[bool, str | None]:
    """Resolve *hostname* without blocking beyond the bounded scan probe budget."""
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(socket.gethostbyname, hostname)
    try:
        return True, future.result(timeout=max(0.1, timeout))
    except (OSError, socket.gaierror, FuturesTimeout):
        return False, None
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def probe_wan_connectivity(timeout: float = 0.65) -> dict[str, object]:
    """Run a fast (<= 2s budget) fixed-endpoint internet & DNS reachability check."""
    adapter = _check_adapter()
    if not adapter.get("connected"):
        return {
            "internet_reachable": False,
            "dns_resolved": False,
            "fault_layer": "adapter",
        }
    # Use fixed public resolvers inside troubleshooter.py to classify LAN-only scans cleanly.
    primary = ping_metrics("1.1.1.1", count=1, timeout=timeout)
    external_reachable = float(primary.get("packet_loss_pct") or 0.0) < 100.0
    if not external_reachable:
        fallback = ping_metrics("8.8.8.8", count=1, timeout=timeout)
        external_reachable = float(fallback.get("packet_loss_pct") or 0.0) < 100.0
    if not external_reachable:
        return {
            "internet_reachable": False,
            "dns_resolved": False,
            "fault_layer": "isp",
        }
    dns_resolved, _ = _resolve_dns_bounded("google.com", timeout=timeout)
    return {
        "internet_reachable": True,
        "dns_resolved": dns_resolved,
        "fault_layer": "none" if dns_resolved else "dns",
    }


def run_quick_troubleshoot() -> dict[str, object]:
    """Diagnose the local adapter, gateway, fixed internet probe, and DNS."""
    adapter = _check_adapter()
    gateway_ip = get_default_gateway()
    gateway_metrics = (
        ping_metrics(gateway_ip, count=4)
        if gateway_ip is not None
        else {
            "avg_latency_ms": None,
            "max_latency_ms": None,
            "packet_loss_pct": 100.0,
            "status": "Unreachable",
        }
    )

    # Fixed single-probe exception outside the LAN: 1.1.1.1/8.8.8.8 isolates ISP loss from gateway or DNS faults.
    probe_attempts: list[dict[str, object]] = []
    external_metrics = ping_metrics("1.1.1.1", count=4)
    probe_attempts.append({"ip_address": "1.1.1.1", **external_metrics})
    external_ip = "1.1.1.1"
    if external_metrics["packet_loss_pct"] == 100:
        fallback_metrics = ping_metrics("8.8.8.8", count=4)
        probe_attempts.append({"ip_address": "8.8.8.8", **fallback_metrics})
        if fallback_metrics["packet_loss_pct"] < 100:
            external_ip = "8.8.8.8"
            external_metrics = fallback_metrics
    external_reachable = external_metrics["packet_loss_pct"] < 100

    try:
        dns_ip = socket.gethostbyname("google.com")
        dns_resolved = True
    except (OSError, socket.gaierror):
        dns_ip = None
        dns_resolved = False

    hops: dict[str, object] = {
        "adapter": adapter,
        "gateway": {
            "ip_address": gateway_ip,
            "reachable": gateway_metrics["packet_loss_pct"] < 100,
            **gateway_metrics,
        },
        "internet": {
            "ip_address": external_ip if external_reachable else None,
            "reachable": external_reachable,
            "avg_latency_ms": external_metrics["avg_latency_ms"],
            "max_latency_ms": external_metrics["max_latency_ms"],
            "packet_loss_pct": external_metrics["packet_loss_pct"],
            "attempts": probe_attempts,
        },
        "dns": {
            "hostname": "google.com",
            "resolved": dns_resolved,
            "ip_address": dns_ip,
        },
    }

    if not adapter["connected"]:
        fault_layer = "adapter"
        verdict_title = "Check your network adapter"
        explanation = "BLIP could not find an active adapter with a usable IPv4 address."
        recommended_actions = [
            "Check that Wi-Fi or Ethernet is enabled and connected.",
            "Reconnect to your network, then run the check again.",
        ]
    elif gateway_ip is None or gateway_metrics["packet_loss_pct"] == 100:
        fault_layer = "router"
        verdict_title = "Check your router or gateway"
        explanation = "Your adapter is active, but the default gateway did not respond."
        recommended_actions = [
            "Check the router power and local network connection.",
            "Reconnect to Wi-Fi or Ethernet and retry the check.",
        ]
    elif not external_reachable:
        fault_layer = "isp"
        verdict_title = "Check your internet connection"
        explanation = "The gateway responds, but neither fixed internet probe responded."
        recommended_actions = [
            "Check your modem and internet service status.",
            "Contact your internet provider if the outage continues.",
        ]
    elif not dns_resolved:
        fault_layer = "dns"
        verdict_title = "Check DNS resolution"
        explanation = "The internet probe responds, but google.com could not be resolved."
        recommended_actions = [
            "Check the DNS server configured for your network.",
            "Restart the router or try a trusted DNS resolver.",
        ]
    else:
        fault_layer = "none"
        verdict_title = "Your connection looks healthy"
        explanation = "The local adapter, gateway, internet probe, and DNS check all responded."
        recommended_actions = ["No action is needed."]

    return {
        "fault_layer": fault_layer,
        "verdict_title": verdict_title,
        "explanation": explanation,
        "recommended_actions": recommended_actions,
        "hops": hops,
    }
