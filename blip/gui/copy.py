"""Shared plain-English copy for the BLIP interface and reports."""

BUTTONS = {
    "scan_network": "Scan network",
    "cancel": "Cancel",
    "export_pdf": "Export PDF",
    "export_html": "Export HTML",
    "copy_summary": "Copy summary",
    "copy_details": "Copy details",
    "check_connection": "Check my connection",
    "got_it": "Got it",
    "start": "Start",
    "check_security": "Check security",
    "try_again": "Try again",
    "scan_again": "Scan again",
    "choose_folder": "Choose folder",
    "view_details": "View details",
    "dismiss": "Dismiss",
}

TROUBLESHOOTER_STEPPER_LABELS = ("Your Wi-Fi", "Your router", "Internet (ISP)")

TECHNICAL_HELP = {
    "avg_latency": {
        "label": "Avg Latency",
        "tooltip": "How long a device usually takes to answer. Lower is better.",
        "good": "Good: under 50 ms",
    },
    "max_latency": {
        "label": "Max Latency",
        "tooltip": "The slowest answer during the test. Big jumps can cause stutters.",
        "good": "Good: steady response times",
    },
    "packet_loss": {
        "label": "Packet Loss",
        "tooltip": "How many messages never got an answer. Even 1–2% can make calls glitchy.",
        "good": "Good: 0%",
    },
    "status": {
        "label": "Status: Healthy / Slow / Unreachable",
        "tooltip": "Responding normally / Responding slowly / Not responding",
        "good": "Good: Healthy",
    },
    "network_health_score": {
        "label": "Network Health Score",
        "tooltip": "One number (0–100) that sums up how your network is doing.",
        "good": "Good: 85–100",
    },
    "open_port": {
        "label": "Open port",
        "tooltip": "A door on a device that is accepting connections. Some doors should stay closed.",
        "good": "Good: only services you recognize",
    },
    "mac_address": {
        "label": "MAC Address",
        "tooltip": "A unique label that helps identify a device on your network.",
        "good": "Good: a recognized device label",
    },
}

HELP_MODAL_TITLE = "What do these numbers mean?"
HELP_MODAL_INTRO = "Plain-English meanings for everything on screen."
HELP_ITEMS = (
    (
        "Network Health Score",
        "One number (0–100) that sums up how your network is doing.",
        "Good: 85–100",
    ),
    (
        "Latency (Avg / Max)",
        "Avg latency is how long a device usually takes to answer. Max latency is the slowest answer; big jumps can cause stutters.",
        "Good: average under 50 ms",
    ),
    (
        "Packet Loss",
        "How many messages never got an answer. Even 1–2% can make calls glitchy.",
        "Good: 0%",
    ),
    (
        "Status (Healthy / Slow / Unreachable)",
        "Responding normally / Responding slowly / Not responding",
        "Good: Healthy",
    ),
    (
        "Activity Readiness",
        "Shows whether your connection is ready for calls, gaming, streaming, or browsing.",
        "Good: Ready",
    ),
    (
        "Open port / risk level",
        "A door on a device that is accepting connections. Some doors should stay closed.",
        "Good: only services you recognize",
    ),
)
MAC_ADDRESS_GLOSSARY = (
    "MAC Address",
    "A unique label that helps identify a device on your network.",
)

STATUS_LABELS = {
    "healthy": "● Healthy",
    "slow": "▲ Slow",
    "unreachable": "✕ Unreachable",
}
STATUS_MEANINGS = {
    "healthy": "Responding normally.",
    "slow": "Responding slowly.",
    "unreachable": "Not responding.",
}
READINESS_LABELS = {
    "ready": "● Ready",
    "limited": "▲ Limited",
    "not_ready": "✕ Not ready",
}
RISK_LABELS = {
    "high": "✕ High risk",
    "medium": "▲ Medium risk",
    "info": "ⓘ Info",
}
RISK_MEANINGS = {
    "high": "Fix soon.",
    "medium": "Worth fixing.",
    "info": "Good to know.",
}
NEW_DEVICE_LABEL = "NEW"
NEW_DEVICE_MEANING = "First time we've seen this device."

EMPTY_STATES = {
    "dashboard": {
        "title": "Let's check your network",
        "message": "Run a quick scan to see your score and what's connected.",
        "action": BUTTONS["scan_network"],
    },
    "devices": {
        "title": "No devices to show yet",
        "message": "Scan your network and everything connected will appear here.",
        "action": BUTTONS["scan_network"],
    },
    "scan_running": {
        "title": "Looking for devices…",
        "message": "This usually takes under a minute.",
        "action": None,
    },
    "ping_test": {
        "title": "Ready when you are",
        "message": "Pick a device and press Start to watch its response time live.",
        "action": BUTTONS["start"],
    },
    "security": {
        "title": "No security check yet",
        "message": "Run a security check to see which doors are open on your devices.",
        "action": BUTTONS["check_security"],
    },
    "report": {
        "title": "Nothing to export yet",
        "message": "Run a scan first, then you can save or share a report.",
        "action": BUTTONS["scan_network"],
    },
    "security_clear": {
        "title": "All clear!",
        "message": "We didn't find any risky open doors on the devices we checked.",
        "action": None,
    },
    "top_actions_clear": {
        "title": "You're all set",
        "message": "Nothing needs your attention right now.",
        "action": None,
    },
    "no_scan_score": {
        "title": "",
        "message": "Run a scan to see your score.",
        "action": BUTTONS["scan_network"],
    },
}

ERROR_MESSAGES = {
    "no_network": (
        "You don't seem to be connected to a network. "
        "Check your Wi-Fi or cable, then try again."
    ),
    "scan_cancelled": (
        "Scan stopped. We found {found} of {total} addresses before you cancelled."
    ),
    "scan_partial": "Some devices didn't answer. They may be asleep or blocking requests.",
    "target_unreachable": (
        "We can't reach {ip_address}. Check that it's turned on and on the same network."
    ),
    "high_latency": (
        "Your network is responding slowly. Average response time is "
        "{avg_latency_ms} ms. Calls and games may lag."
    ),
    "packet_loss": (
        "Some data isn't getting through ({loss_pct}% lost). "
        "Try restarting your router."
    ),
    "needs_permission": "Windows needs your OK to run this check. Choose Yes when asked.",
    "export_failed": (
        "We couldn't save the report. Pick a different folder and try again."
    ),
    "unknown": (
        "Something went wrong on our side. Nothing was changed on your devices. "
        "Try again, or copy the details to share."
    ),
}

LOADING_MESSAGES = {
    "scan_progress": "{completed} / {total} hosts",
    "scan_complete": "Scan complete · {device_count} {device_word} found",
    "last_scan": "Last scan: {time}",
    "scanning": "Scanning…",
    "checking_router": "Checking your router…",
    "checking_internet_provider": "Checking internet provider…",
    "checking": "Checking…",
    "copied": "✓ Copied",
}

DISPLAY_DURATIONS_SECONDS = {"copied": 2, "scan_complete": 5}


def scan_complete_message(device_count: int) -> str:
    """Format the scan-complete message with correct singular/plural wording."""
    device_word = "device" if device_count == 1 else "devices"
    return LOADING_MESSAGES["scan_complete"].format(
        device_count=device_count,
        device_word=device_word,
    )
