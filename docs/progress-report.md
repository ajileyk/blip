# BLIP Progress Report

**Project:** BLIP - A Network Monitoring and Performance Analysis System  
**Course:** CCS 234 - Networks and Communications  
**Group:** 2 (BSCS4A-AI)  
**Reporting scope:** Early implementation milestone (approximately 30% of the
planned system)

## 1. System Design

BLIP is designed as a local-first Windows desktop application that analyzes
network behavior using the seven-layer OSI model. The application does not
implement the OSI protocols itself; instead, it observes and tests the layers
through Windows networking interfaces and presents the results to the user.

```mermaid
flowchart TB
    L7["Layer 7 - Application<br/>BLIP GUI, reports, security recommendations"]
    L6["Layer 6 - Presentation<br/>JSON device data, Jinja2 HTML, chart formatting"]
    L5["Layer 5 - Session<br/>Scan sessions, ping tests, report-history selection"]
    L4["Layer 4 - Transport<br/>TCP connect_ex() port checks: 21, 22, 23, 80, 443, 445, 3389"]
    L3["Layer 3 - Network<br/>IPv4 address, subnet/CIDR validation, ICMP ping, packet loss"]
    L2["Layer 2 - Data Link<br/>ARP table lookup and MAC-address discovery"]
    L1["Layer 1 - Physical<br/>Active network interface and link availability"]
    Store[("SQLite scan history")]
    Network["Private local network"]

    L7 --> L6 --> L5 --> L4 --> L3 --> L2 --> L1
    L5 --> Store
    L4 --> Network
    L3 --> Network
    L2 --> Network
    L1 --> Network
```

### OSI-layer responsibilities

| OSI layer | BLIP responsibility | Evidence or implementation |
|---|---|---|
| 7. Application | User controls, reports, recommendations | Tkinter pages and Jinja2 reports |
| 6. Presentation | Format and present measurements | Device dictionaries, JSON port lists, charts, HTML |
| 5. Session | Group operations into reusable scan sessions | SQLite `scans` records and report history |
| 4. Transport | Identify reachable TCP services | Threaded `socket.connect_ex()` port scan |
| 3. Network | Measure IP reachability and performance | `ipaddress`, ICMP ping, latency, packet loss |
| 2. Data Link | Identify local network hardware | Windows `arp -a` MAC-address parsing |
| 1. Physical | Determine the active local connection | `psutil` interface and IPv4 address detection |

### Current implementation slice

This report intentionally covers only the first implementation slice:

- **Layers 1-3:** local interface detection, private-subnet validation,
  concurrent ICMP discovery, latency, and packet-loss metrics;
- **Layer 2:** ARP/MAC lookup with graceful fallback;
- **Layer 4:** basic TCP port discovery on a selected local device;
- **Layers 5-7:** scan persistence, status classification, GUI display, and
  report generation.

The full requirements list, complete architecture, and detailed diagrams are
available in [system-design.md](system-design.md).

## 2. Screenshots

Capture **three screenshots only** to keep the report concise:

1. **Dashboard:** show the local IP/subnet summary, scan button, counters, and
   latency chart. Use a private test network and hide personal device names if
   necessary.
2. **Devices:** show the Treeview with IP address, latency, packet loss, and
   color-coded status.
3. **Test evidence:** show the terminal command `python -m pytest -q` and the
   passing test summary, or show the generated HTML report in a browser.

Suggested captions:

- *Figure 1. BLIP dashboard displaying local network information.*
- *Figure 2. Discovered devices with performance status classification.*
- *Figure 3. Initial validation and report-generation evidence.*

## 3. Sample Code

The following short example demonstrates the completed status-classification
rule without including the whole scanner implementation:

```python
from blip.core.analyzer import classify_status

status = classify_status(
    avg_latency_ms=42,
    packet_loss_pct=0,
)

print(status)  # Healthy
```

The related unit test verifies the three main outcomes:

```python
assert classify_status(20, 0) == "Healthy"
assert classify_status(100, 0) == "Slow"
assert classify_status(20, 100) == "Unreachable"
```

## 4. Accomplishments

- Established the Python 3.11+ project structure and Windows setup flow.
- Implemented local/private IPv4 subnet validation.
- Added threaded discovery support using ICMP, ARP lookup, and hostname
  resolution with graceful fallbacks.
- Added latency, packet-loss, and device-status analysis.
- Added SQLite tables and helper methods for scan history.
- Added initial tests for subnet validation, status classification, and database
  persistence.
- Confirmed the current test suite passes: **7 tests passed**.

## 5. Remaining Tasks

- Conduct a live scan on a controlled `/24` test network and record the actual
  completion time.
- Improve GUI polish, accessibility, and user-facing error messages.
- Complete report-history interactions and optional PDF export testing.
- Add more tests for timeouts, ICMP permission failures, ARP parsing, port
  scanning, and disconnected-network behavior.
- Perform final requirements review against FR-1 through FR-12 and the
  non-functional requirements.

## Recommended evidence checklist

Before submitting this report, replace the screenshot guidance above with:

- the date and test environment (Windows version and Python version);
- a redacted dashboard screenshot;
- one device-table screenshot;
- one test or generated-report screenshot;
- a short note stating whether the live `/24` scan target was achieved.