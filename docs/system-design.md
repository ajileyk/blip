# BLIP System Design and Architecture

## 1. Architectural overview

BLIP is a local-first Windows 11 desktop application built with Python
3.12–3.13 for everyday local network monitoring, plain-English fault
isolation, real-time latency tracking, and actionable security and diagnostic
reporting. The presentation layer communicates with the scanning,
troubleshooting, analysis, persistence, and reporting modules through typed
Python APIs. Arbitrary subnet and port scanning never leaves the private/local
IPv4 boundary.

```mermaid
flowchart TB
    User["Everyday User / Network Admin"]
    UI["Tkinter/ttk Desktop UI<br/>Dashboard - Devices - Ping & Live Watch - Reports - Security<br/>Health Score - Activity Badges - Threshold Alerts - Help Decoder"]
    Workers["Background Workers<br/>threading + ThreadPoolExecutor + Event Cancel"]
    Core["Core Services"]
    Scanner["Scanner & Troubleshooter<br/>psutil - socket - ipaddress - ipconfig/route<br/>icmplib + ping.exe fallback - arp -a - OUI Lookup - TCP connect"]
    Analyzer["Analyzer & Advisory<br/>Health Score - Activity Readiness<br/>New-Device Diff - Port Risk Advisor - Top 3 Actions"]
    DB[("SQLite<br/>blip_history.db")]
    Report["Reporting<br/>Jinja2 HTML - fpdf2 PDF - Clipboard Summary"]
    Local["Private Local Network<br/>Gateway - LAN Hosts - ARP - Reverse DNS"]
    Probe["Fixed ISP/DNS Probe Only<br/>1.1.1.1 / 8.8.8.8 + DNS check"]
    Files["Exported Action Plan Reports"]

    User --> UI
    UI --> Workers
    Workers --> Core
    Core --> Scanner
    Core --> Analyzer
    Scanner <--> Local
    Scanner -.->|3-Hop Troubleshooter Only| Probe
    Scanner --> Analyzer
    Analyzer --> DB
    Scanner --> DB
    DB --> UI
    DB --> Report
    Analyzer --> Report
    Report --> Files
```

## 2. Component responsibilities

| Component | Responsibility | Main implementation |
|---|---|---|
| Application entry point | Initialize/migrate SQLite database and launch Tkinter | `main.py` |
| GUI & Live Watch | Five-page sidebar UI, Health Score & Activity cards, Live Watch chart, scan progress/cancel, threshold alerts, nickname editor, metric decoder, clipboard copy | `blip/gui/app_window.py` |
| Network & Gateway detection | Detect active IPv4 address, netmask, interface, CIDR subnet, and Windows default gateway | `blip/core/` (`get_local_network_info()`, `get_default_gateway()`) |
| Discovery & Role tagging | Cancelable concurrent ICMP/`ping.exe` sweep, Windows ARP parsing, reverse DNS, and role tagging (`This PC`, `Main Router`, `Local Device`) | `blip/core/scanner.py` (`discover_devices()`) |
| Offline OUI lookup | Map MAC address prefixes to device manufacturers completely offline | `blip/core/oui_lookup.py` (`lookup_vendor()`) |
| 3-Hop Troubleshooter | Isolate PC adapter vs. Router/Gateway vs. ISP/DNS failures with plain-English diagnosis | `blip/core/troubleshooter.py` (`run_quick_troubleshoot()`) |
| Performance & Live Watch | Compute avg/max latency and packet loss for sweeps and continuous 1–2s Live Watch polling | `blip/core/scanner.py` (`ping_metrics()`) |
| Port discovery | Check common TCP ports on a selected private host | `blip/core/scanner.py` (`scan_ports()`) |
| Analysis & Security | Status classification, 0–100 Health Score, Activity Readiness, new-device diffing, risk-ranked port fixes, Top 3 Priority Actions, scan trend comparison | `blip/core/analyzer.py` |
| Persistence | Store scan sessions, device measurements, known MAC baselines, and custom nicknames | `blip/database/db_manager.py` |
| Reporting | Render actionable HTML and PDF reports (with glossary) and plain-text tech-support summaries | `blip/reporting/report_generator.py`, `templates/report_template.html` |

## 3. Scan, Live Watch, and Troubleshooter sequences

All network operations run outside the Tkinter event loop. Progress updates,
Live Watch samples, and final diagnostics return to the UI via `root.after()`,
keeping all widget and Matplotlib mutations on the main thread.

### 3.1 Subnet Discovery & Actionable Analysis Flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Tkinter_UI
    participant Worker as Background_Worker
    participant Scanner as Core_Scanner
    participant Network as Private_Subnet
    participant Analyzer
    participant DB as SQLite

    User->>UI: Start Network Scan
    UI->>Worker: Spawn daemon thread (with cancel_event)
    Worker->>Scanner: get_local_network_info() + get_default_gateway()
    Scanner-->>Worker: Private CIDR subnet + Gateway IP
    Worker->>Scanner: discover_devices(subnet, progress_cb, cancel_event)
    par Concurrent host checks
        Scanner->>Network: ICMP ping (or Windows ping.exe fallback)
        Scanner->>Network: Read ARP table + offline OUI vendor lookup
        Scanner->>Network: Reverse DNS lookup
    end
    Scanner-->>UI: root.after(progress X/N hosts)
    Network-->>Scanner: Reachability, MAC, and identity data
    Scanner-->>Worker: Enriched device list (avg, max, loss, vendor, role)
    Worker->>DB: get_known_macs(), get_nicknames(), get_previous_scan_summary()
    Worker->>Analyzer: Evaluate Health Score, Activity Readiness, New Devices, Top 3 Actions
    Analyzer-->>Worker: Full analysis & actionable recommendations
    Worker->>DB: save_scan(session, devices) & upsert_device_profiles()
    DB-->>Worker: Scan ID
    Worker-->>UI: root.after(render dashboard, alerts, charts, tables)
    UI-->>User: Health Score, Readiness badges, device table, alerts
```

### 3.2 3-Hop Troubleshooter & Live Watch Flows

```mermaid
sequenceDiagram
    actor User
    participant UI as Tkinter_UI
    participant Worker as Background_Worker
    participant Probe as Troubleshooter_or_Ping
    participant Local as Adapter_and_Gateway
    participant Ext as Probe_1_1_1_1_and_DNS

    alt 1-Click Quick Health Check
        User->>UI: Click Quick Health Check
        UI->>Worker: Start 3-hop diagnostic thread
        Worker->>Local: Hop 1 - Check NIC link state (psutil)
        Worker->>Local: Hop 2 - Ping default gateway
        Worker->>Ext: Hop 3 - Ping 1.1.1.1 / 8.8.8.8 + resolve google.com
        Worker-->>UI: root.after(fault_layer + plain-English fixes)
    else Live Watch Monitor
        User->>UI: Start Live Watch on selected host
        loop Every 1.5s until stop_event is set
            Worker->>Probe: ping_metrics(target, count=1)
            Probe-->>Worker: Sample latency / timeout
            Worker-->>UI: root.after(append sample & redraw Matplotlib chart)
        end
    end
```

## 4. Local-network boundary & safety exception

```mermaid
flowchart LR
    BLIP["BLIP Application"]
    Validate{"Private IPv4<br/>network or host?"}
    Router["Local Router"]
    Devices["Local Devices"]
    Reject["Reject with structured error"]
    Troubleshoot["3-Hop Troubleshooter<br/>Fixed probe: 1.1.1.1 / 8.8.8.8 + DNS"]

    BLIP -->|discover_devices / scan_ports| Validate
    Validate -->|Yes| Router
    Router --> Devices
    Validate -->|No| Reject
    BLIP -.->|run_quick_troubleshoot only| Troubleshoot
```

`validate_scan_network()` accepts only private IPv4 networks, and
`scan_ports()` applies the same private-host restriction. This deliberate
boundary keeps BLIP scoped to local network monitoring rather than external
port or Internet scanning. The **only** outbound check outside the local subnet
is `run_quick_troubleshoot()`, which tests a hardcoded connectivity endpoint
(`1.1.1.1` with `8.8.8.8` fallback) and resolves a single domain (`google.com`)
solely to distinguish local Wi-Fi/router issues from ISP or DNS issues.

## 5. Persistence design

```mermaid
erDiagram
    SCANS ||--o{ DEVICES : contains
    DEVICE_PROFILES ||--o{ DEVICES : enriches
    SCANS {
        integer id PK
        string scan_id
        datetime timestamp
        string subnet
        float duration_sec
        integer health_score
        float avg_latency
        float packet_loss
    }
    DEVICES {
        integer id PK
        integer scan_id FK
        string ip_address
        string hostname
        string mac_address
        string vendor
        string device_role
        float avg_latency
        float max_latency
        float packet_loss
        string status
        boolean is_new
        json open_ports
    }
    DEVICE_PROFILES {
        string mac_address PK
        string nickname
        string vendor
        datetime first_seen
        datetime last_seen
    }
```

- **`scans`** records each scan session, completion time, aggregate latency and
  loss, and `health_score` to enable scan-over-scan trend comparisons.
- **`devices`** stores per-scan measurements—explicitly preserving both
  `avg_latency` and `max_latency`—along with `vendor`, `device_role`, `is_new`,
  and JSON-serialized `open_ports`.
- **`device_profiles`** is keyed by `mac_address` so user-assigned custom
  nicknames (e.g., *"Living Room TV"*) persist across scans and previously unseen
  MAC addresses can be flagged as unfamiliar/new devices.

## 6. Threading and error-handling model

1. The UI launches daemon worker threads for subnet scans, 3-hop
   troubleshooting, Live Watch polling, and TCP port scans.
2. Subnet discovery uses a bounded `ThreadPoolExecutor` paired with a
   `threading.Event` (`cancel_event`) checked before/between host checks so
   users can cancel a `/24` scan cleanly at any time.
3. Windows `subprocess` helpers (`ping.exe`, `arp -a`, `ipconfig`/`route print`)
   set `CREATE_NO_WINDOW` to prevent console flashes in the GUI.
4. ICMP raw-socket permission errors automatically fall back to Windows
   `ping.exe`, ensuring full functionality for standard non-administrator
   Windows 11 accounts.
5. Disconnected adapters, DNS failures, timeouts, unavailable ARP entries, and
   missing reverse DNS return structured results with plain-English recovery
   steps rather than unhandled exceptions.
6. Only the Tkinter main thread mutates widgets or Matplotlib canvases via
   `root.after()`.

This model meets the non-functional target of completing a normal `/24` scan in
under 60 seconds while keeping the interface responsive and approachable.

## 7. OSI-layer mapping

BLIP observes and diagnoses the Windows networking stack across OSI Layers 1–7
to turn low-level protocol telemetry into plain-English guidance.

```mermaid
flowchart TB
    L7["Layer 7 - Application<br/>Tkinter UI, Health Score, 3-Hop DNS/ISP Advisor, HTML/PDF Action Reports"]
    L6["Layer 6 - Presentation<br/>JSON port data, Matplotlib charts, HTML/PDF formatting, Glossary"]
    L5["Layer 5 - Session<br/>Scan sessions, Live Watch loop, SQLite baseline & nickname history"]
    L4["Layer 4 - Transport<br/>Threaded TCP connect_ex() port checks + plain-English risk mapping"]
    L3["Layer 3 - Network<br/>Private IPv4/CIDR, gateway & ISP ICMP checks, avg/max latency, packet loss"]
    L2["Layer 2 - Data Link<br/>arp -a MAC discovery and offline OUI vendor lookup"]
    L1["Layer 1 - Physical<br/>psutil interface link-up/speed checks and disconnected-state detection"]
    Network["Private Local Network & Fixed Probe"]

    L7 --> L6 --> L5 --> L4 --> L3 --> L2 --> L1
    L4 --> Network
    L3 --> Network
    L2 --> Network
    L1 --> Network
```

| Layer | BLIP implementation |
|---|---|
| 7. Application | Plain-English GUI controls, DNS resolution check (`google.com`), HTML/PDF Action Plan reports, and security fix guidance |
| 6. Presentation | Structured device data, JSON port lists, rolling/static Matplotlib charts, HTML/PDF rendering, and metric glossary |
| 5. Session | Scan IDs, timestamps, Live Watch continuous sessions, report-history comparisons, and persistent device nicknames |
| 4. Transport | Threaded TCP `connect_ex()` port discovery paired with risk-ranked remediation tips |
| 3. Network | Private IPv4 validation, default gateway & ISP ICMP reachability, average/maximum latency, and packet loss |
| 2. Data Link | `arp -a` MAC-address discovery and offline OUI manufacturer identification |
| 1. Physical | `psutil` adapter status/link verification and plain-English disconnected-network recovery |