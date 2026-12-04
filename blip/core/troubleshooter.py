"""Local adapter, gateway, and fixed-endpoint connectivity diagnostics."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
import ipaddress
import re
import socket
import subprocess

from .scanner import (
    NetworkInfo,
    _private_ipv4_address,
    get_local_network_info,
    is_virtual_interface,
    ping_metrics,
)

try:
    import psutil
except ImportError:  # pragma: no cover - requirements install psutil
    psutil = None


_IPV4_PATTERN = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_ADAPTER_HEADER_PREFIX_RE = re.compile(
    r"^(?:wireless\s+lan|ethernet|tunnel|unknown|ppp)\s+adapter\s+",
    re.IGNORECASE,
)


def _valid_gateway_ip(candidate_text: str, *, require_private: bool) -> str | None:
    try:
        ip_obj = ipaddress.ip_address(candidate_text.strip())
    except ValueError:
        return None
    if (
        not isinstance(ip_obj, ipaddress.IPv4Address)
        or ip_obj.is_unspecified
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
    ):
        return None
    if require_private and not ip_obj.is_private:
        return None
    return str(ip_obj)


def _parse_route_print_gateway(
    stdout: str,
    local_ip: str | None,
    *,
    require_private: bool,
) -> str | None:
    """Extract the lowest-metric default gateway matching *local_ip* from Windows route print."""
    candidates: list[tuple[int, str]] = []
    in_persistent = False
    for raw_line in stdout.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        lowered = stripped.casefold()
        if lowered.startswith("persistent routes"):
            in_persistent = True
            continue
        if lowered.startswith("active routes"):
            in_persistent = False
            continue
        if in_persistent:
            continue
        fields = stripped.split()
        if len(fields) < 4 or fields[0:2] != ["0.0.0.0", "0.0.0.0"]:
            continue
        gateway = _valid_gateway_ip(fields[2], require_private=require_private)
        if gateway is None:
            continue
        try:
            iface_ip = ipaddress.ip_address(fields[3])
        except ValueError:
            continue
        if not isinstance(iface_ip, ipaddress.IPv4Address):
            continue
        if local_ip is not None and str(iface_ip) != local_ip:
            continue
        metric = int(fields[4]) if len(fields) >= 5 and fields[4].isdigit() else 999999
        candidates.append((metric, gateway))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _adapter_matches_interface(header_name: str, target_interface: str) -> bool:
    cleaned_target = target_interface.strip().casefold()
    if not cleaned_target or cleaned_target == "unknown":
        return False
    cleaned_header = header_name.strip().rstrip(":").strip()
    short_header = _ADAPTER_HEADER_PREFIX_RE.sub("", cleaned_header).strip().casefold()
    return cleaned_header.casefold() == cleaned_target or short_header == cleaned_target


def _parse_ipconfig_gateway(
    stdout: str,
    local_interface: str,
    local_ip: str | None,
    local_subnet: ipaddress.IPv4Network | None,
    *,
    require_private: bool,
) -> str | None:
    """Extract a default gateway from ipconfig scoped to the active non-virtual adapter."""
    sections: list[tuple[str, list[str], list[str]]] = []
    current_header = ""
    current_ips: list[str] = []
    current_gws: list[str] = []
    reading_gw = False

    for line in stdout.splitlines():
        if line and not line[0].isspace() and line.rstrip().endswith(":"):
            if current_header:
                sections.append((current_header, current_ips, current_gws))
            current_header = line.rstrip()[:-1].strip()
            current_ips = []
            current_gws = []
            reading_gw = False
            continue
        if not current_header:
            continue
        if ":" in line:
            label, value = line.split(":", 1)
            reading_gw = False
            label_lower = label.casefold()
            if "ipv4 address" in label_lower or "ip address" in label_lower:
                for match in _IPV4_PATTERN.findall(value):
                    current_ips.append(match)
            elif "default gateway" in label_lower:
                reading_gw = True
                for match in _IPV4_PATTERN.findall(value):
                    gw = _valid_gateway_ip(match, require_private=require_private)
                    if gw:
                        current_gws.append(gw)
        elif reading_gw and line.strip():
            for match in _IPV4_PATTERN.findall(line):
                gw = _valid_gateway_ip(match, require_private=require_private)
                if gw:
                    current_gws.append(gw)
        else:
            reading_gw = False

    if current_header:
        sections.append((current_header, current_ips, current_gws))

    # 1) Exact match against active non-virtual adapter interface name.
    for header, _ips, gateways in sections:
        if is_virtual_interface(header) or not gateways:
            continue
        if _adapter_matches_interface(header, local_interface):
            return gateways[0]

    # 2) Fallback to any non-virtual adapter whose IPv4 address matches local_ip or falls in local_subnet.
    for header, ips, gateways in sections:
        if is_virtual_interface(header) or not gateways:
            continue
        for ip_str in ips:
            if local_ip is not None and ip_str == local_ip:
                return gateways[0]
            if local_subnet is not None:
                try:
                    if ipaddress.ip_address(ip_str) in local_subnet:
                        return gateways[0]
                except ValueError:
                    continue

    return None


def get_default_gateway() -> str | None:
    """Read the active LAN default gateway without selecting VPN/virtual adapters."""
    # Parse native Windows routing and ipconfig output to avoid C/Npcap dependencies like netifaces.
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        local_info = get_local_network_info()
    except (OSError, RuntimeError, ValueError):
        local_info = NetworkInfo("", "", "unknown")

    private_local_ip = _private_ipv4_address(local_info.ip_address)
    local_ip = str(private_local_ip) if private_local_ip is not None else None
    local_is_private = local_ip is not None
    try:
        parsed_subnet = ipaddress.ip_network(local_info.subnet, strict=False)
        local_subnet = parsed_subnet if isinstance(parsed_subnet, ipaddress.IPv4Network) else None
    except ValueError:
        local_subnet = None

    try:
        result = subprocess.run(
            ["route", "print", "-4", "0.0.0.0"],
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
        gateway = _parse_route_print_gateway(
            result.stdout,
            local_ip,
            require_private=local_is_private,
        )
        if gateway is not None:
            return gateway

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
    return _parse_ipconfig_gateway(
        result.stdout,
        local_info.interface,
        local_ip,
        local_subnet,
        require_private=local_is_private,
    )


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

    gateway_timed_out = gateway_ip is None or gateway_metrics["packet_loss_pct"] == 100
    if not adapter["connected"]:
        fault_layer = "adapter"
        verdict_title = "Check your network adapter"
        explanation = "BLIP could not find an active adapter with a usable IPv4 address."
        recommended_actions = [
            "Check that Wi-Fi or Ethernet is enabled and connected.",
            "Reconnect to your network, then run the check again.",
        ]
    elif gateway_timed_out and not external_reachable:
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
        if gateway_timed_out:
            explanation = (
                "The internet probe responds (while the router blocks direct ICMP pings), "
                "but google.com could not be resolved."
            )
        else:
            explanation = "The internet probe responds, but google.com could not be resolved."
        recommended_actions = [
            "Check the DNS server configured for your network.",
            "Restart the router or try a trusted DNS resolver.",
        ]
    elif gateway_timed_out:
        fault_layer = "none"
        verdict_title = "Internet is working (router blocks ICMP pings)"
        explanation = (
            "Your internet connection and DNS are working, even though the router "
            "did not reply directly to ICMP pings (often because ping replies are disabled "
            "or AP isolation is enabled)."
        )
        recommended_actions = [
            "No internet action is needed—your connection is working normally.",
            "If you expect direct router ping replies, check whether ICMP ping blocking or AP isolation is enabled.",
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
