# BLIP System Design and Architecture

## 1. Architectural overview

BLIP is a local-first Windows 11 desktop application built on a three-tier
architecture. Its primary presentation layer uses **`pywebview` (Windows 11
Edge WebView2)** running a 100% offline HTML/CSS/SVG interface connected to
Python via a JSON-safe `js_api` bridge (`blip/gui/web_api.py`), while preserving
a legacy Tkinter fallback (`--tk`). Arbitrary subnet and port scanning never
leaves the private/local IPv4 boundary.

```mermaid
flowchart TB
    User["Everyday User / Network Admin"]
    UI["pywebview Desktop UI (Edge WebView2)<br/>Offline HTML/CSS/SVG - Light & Dark Themes<br/>Radar Chart - Range Bars - Live Watch - Insights"]
    Bridge["Python Bridge API<br/>blip/gui/web_api.py + web_window.py"]
    Workers["Background Workers<br/>threading + ThreadPoolExecutor + Event cancel"]
    Core["Core Services"]
    Scanner["Scanner & Troubleshooter<br/>psutil - socket - ipaddress - ipconfig/route<br/>icmplib + ping.exe fallback - arp -a - OUI lookup"]
    Analyzer["Analyzer & Advisory<br/>Health Score - 5-Axis Radar - Activity Readiness<br/>New-Device Diff - Port Risk Advisor - Top 3 Actions"]
    DB[("SQLite<br/>blip_history.db")]
    Report["Reporting<br/>Jinja2 HTML - fpdf2 PDF - Clipboard Summary"]
    Local["Private Local Network<br/>Gateway - LAN Hosts - ARP - rDNS"]
    Probe["Fixed ISP/DNS Probe Only<br/>1.1.1.1 / 8.8.8.8 + DNS check"]
    Files["Exported Action Reports"]

    User --> UI
    UI <--> Bridge
    Bridge --> Workers
    Workers --> Core
    Core --> Scanner
    Core --> Analyzer
    Scanner <--> Local
    Scanner -. "3-Hop Troubleshooter Only" .-> Probe
    Scanner --> Analyzer
    Analyzer --> DB
    Scanner --> DB
    DB --> Bridge
    DB --> Report
    Analyzer --> Report
    Report --> Files
```

## 2. Component responsibilities

| Component | Responsibility | Main implementation |
|---|---|---|
| Application entry point | Initialize DB and launch `pywebview` (or `--tk` fallback) | `main.py` |
| Desktop Web UI | Responsive 5-page layout, Light/Dark themes, SVG Radar/Trend/Ring charts, range bars, animations | `blip/gui/web/` (`index.html`, `styles.css`, `app.js`) |
| Python ↔ JS Bridge | Expose JSON-safe APIs, infer device types, format insights & radar scores, push live events | `blip/gui/web_api.py`, `blip/gui/web_window.py` |
| Shared Tokens & Copy | Central palette tokens (Light/Dark + RGB) and plain-English copy/glossary | `blip/gui/theme.py`, `blip/gui/copy.py` |
| Legacy GUI Fallback | Optional Tkinter/`ttk` fallback UI (`--tk`) | `blip/gui/app_window.py`, `blip/gui/styles.py` |
| Network & Discovery | Select real LAN/Wi-Fi adapter (skipping VPN/virtual NICs), cancelable sweep, ARP/MAC, rDNS, port scan | `blip/core/scanner.py` |
| Offline OUI Lookup | Map MAC prefixes to hardware vendors without internet access | `blip/core/oui_lookup.py` |
| 3-Hop Troubleshooter | Isolate PC adapter vs. Router/Gateway vs. ISP/DNS faults in plain English | `blip/core/troubleshooter.py` |
| Analysis & Security | Health Score (0–100), Activity Readiness, new-device diffing, risk-ranked port fixes, Top 3 Actions | `blip/core/analyzer.py` |
| Persistence | Store scan sessions, device measurements, known MAC baselines, and custom nicknames | `blip/database/db_manager.py` |
| Reporting | Render HTML and PDF Action Plan reports + plain-text tech support summary | `blip/reporting/report_generator.py`, `templates/report_template.html` |

## 3. Scan, Live Watch, and Troubleshooter sequences

All network operations execute in Python daemon threads outside the UI thread.
Progress updates, Live Watch ticks, and completion payloads are pushed safely
to the WebView via `window.evaluate_js(...)`.

```mermaid
sequenceDiagram
    actor User
    participant WebUI as pywebview_UI
    participant Bridge as web_api_Bridge
    participant Worker as Background_Worker
    participant Scanner
    participant Network as Private_Subnet
    participant Analyzer
    participant DB as SQLite

    User->>WebUI: Click Scan Network
    WebUI->>Bridge: pywebview.api.start_scan()
    Bridge->>Worker: Start discovery thread (with cancel_event)
    Worker->>Scanner: get_local_network_info() + get_default_gateway()
    Scanner-->>Worker: Private LAN CIDR + Gateway IP
    Worker->>Scanner: discover_devices(subnet, progress_cb, cancel_event)
    par Concurrent host checks
        Scanner->>Network: ICMP ping (or ping.exe fallback)
        Scanner->>Network: Read ARP table + offline OUI vendor lookup
        Scanner->>Network: Reverse DNS lookup
    end
    Scanner-->>Bridge: progress_cb(completed, total, active)
    Bridge-->>WebUI: window.evaluate_js(onScanProgress)
    Network-->>Scanner: Reachability and identity data
    Scanner-->>Worker: Device metrics (avg, max, loss, MAC, vendor)
    Worker->>DB: get_known_macs() & get_previous_scan_summary()
    Worker->>Analyzer: evaluate_scan(devices, known_macs, prev_summary)
    Analyzer-->>Worker: Health Score, Readiness, New Devices, Top 3 Actions
    Worker->>DB: save_scan(session, devices) & upsert_device_profiles()
    DB-->>Worker: Scan ID
    Worker-->>Bridge: Scan payload + Radar axes + Insights
    Bridge-->>WebUI: window.evaluate_js(onScanComplete)
    WebUI-->>User: Animated score ring, radar, range bars, insights
```

## 4. Local-network boundary & safety exception

```mermaid
flowchart LR
    BLIP["BLIP application"]
    Validate{"Private IPv4<br/>network or host?"}
    Router["Local router"]
    Devices["Local devices"]
    Reject["Reject with structured error"]
    Troubleshoot["3-Hop Troubleshooter<br/>(Fixed single probe: 1.1.1.1 / 8.8.8.8 + DNS)"]

    BLIP -- "discover_devices / scan_ports" --> Validate
    Validate -- Yes --> Router
    Router --> Devices
    Validate -- No --> Reject
    BLIP -- "run_quick_troubleshoot only" --> Troubleshoot
```

`get_local_network_info()` filters out virtual/VPN interfaces (such as Radmin VPN,
WSL, Hyper-V, VMware, VirtualBox, and Tailscale) so BLIP targets the user's
real private LAN/Wi-Fi subnet. `validate_scan_network()` and `scan_ports()`
strictly reject non-private IPv4 targets. The **only** outbound check outside
the local subnet is `run_quick_troubleshoot()`, which pings a hardcoded probe
(`1.1.1.1` / `8.8.8.8`) and resolves `google.com` to isolate Router vs. ISP
faults.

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

- **`scans`** records session telemetry and overall `health_score` for
  scan-over-scan comparison and trend charts.
- **`devices`** stores per-scan metrics (retaining both `avg_latency` and
  `max_latency`), `vendor`, `device_role`, `is_new`, and JSON `open_ports`.
- **`device_profiles`** is keyed by `mac_address` so user nicknames persist
  across scans and unseen MACs can be flagged as `is_new`.

## 6. Threading and error-handling model

1. `web_api.py` launches daemon worker threads for subnet scans, 3-hop
   troubleshooting, Live Watch loops, and port scans.
2. Discovery uses a bounded `ThreadPoolExecutor` with a `threading.Event`
   cancellation flag checked between tasks.
3. ICMP permission failures automatically fall back to Windows `ping.exe`.
4. Disconnected adapters, DNS failures, timeouts, and missing ARP/rDNS entries
   return structured JSON objects with plain-English recovery guidance.
5. `web_window.py` guards `window.evaluate_js(...)` calls against window-close
   races and stops any active scan or Live Watch loop cleanly on exit.

## 7. OSI-layer mapping

| Layer | BLIP implementation |
|---|---|
| 7. Application | Responsive `pywebview` UI, 3-hop DNS/ISP diagnosis, HTML/PDF Action Plan reports, plain-English port fix guides |
| 6. Presentation | JSON bridge payloads, SVG Radar/Trend/Ring charts, latency range bars, Light/Dark themes, HTML/PDF formatting |
| 5. Session | Scan IDs, timestamps, Live Watch sessions, baseline history & nickname persistence |
| 4. Transport | Threaded TCP `connect_ex()` port discovery mapped to plain-English risk advisories |
| 3. Network | Private IPv4 validation, LAN adapter selection, gateway/ISP ICMP reachability, avg/max latency, packet loss |
| 2. Data Link | `arp -a` MAC-address discovery, offline OUI vendor lookup, and device-type inference |
| 1. Physical | `psutil` adapter link-up/speed checks and disconnected-network recovery |