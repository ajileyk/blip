# BLIP System Design and Architecture

## 1. Architectural overview

BLIP is a local-first Windows 11 desktop application built on a three-tier
architecture. Its primary presentation layer uses **`pywebview` (Windows 11
Edge WebView2)** running a 100% offline macOS-inspired pointer-first
HTML/CSS/SVG interface connected to Python via a JSON-safe `js_api` bridge
(`blip/gui/web_api.py`), while preserving a legacy Tkinter fallback (`--tk`).
Arbitrary subnet and port scanning never leaves the private/local IPv4 boundary.

```mermaid
flowchart TB
    User["Everyday User / Network Admin"]
    UI["pywebview Desktop UI (Edge WebView2)<br/>3-Region Shell + Status Bar - Light & Dark Themes<br/>Score Ring - 5-Axis Radar - Trend - Inspector - Live Watch"]
    Bridge["Python Bridge API<br/>blip/gui/web_api.py + web_window.py"]
    Workers["Background Workers<br/>threading + ThreadPoolExecutor + Event cancel"]
    Core["Core Services"]
    Scanner["Scanner & Troubleshooter<br/>psutil - socket - ipaddress - route/ipconfig<br/>icmplib + ping.exe fallback - arp -a - OUI lookup"]
    Analyzer["Analyzer & Advisory<br/>Unified Score Scale + Critical-Factor Cap<br/>Activity Readiness - New-Device Diff - Port Advisor"]
    DB[("SQLite (blip_history.db)<br/>scans - devices - device_profiles - expected_findings")]
    Report["Reporting<br/>Jinja2 HTML - fpdf2 PDF - Clipboard Summary"]
    Local["Private Local Network<br/>Gateway - LAN Hosts - ARP - rDNS"]
    Probe["Fixed ISP/DNS Probe Only<br/>1.1.1.1 / 8.8.8.8 + google.com DNS"]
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
| Desktop Web UI | Fixed 3-region macOS shell + status bar, 5 pages (`Dashboard`, `Devices`, `Live Watch`, `Reports`, `Security`), Light/Dark themes, SVG Radar/Trend/Ring/Sparkline/Live Watch charts, geometry-matched skeletons, and accessible dialogs/popovers | `blip/gui/web/` (`index.html`, `styles.css`, `app.js`) |
| Python ↔ JS Bridge | Expose JSON-safe `BlipWebApi` methods (`get_initial_state`, `start_scan`, `cancel_scan`, `run_troubleshoot`, `rename_device`, `get_device_history`, `start_live_watch`, `stop_live_watch`, `ping_single_device`, `scan_device_ports`, `mark_finding_expected`, `recheck_device_port`, `get_scan_report`, `export_html`, `export_pdf`, `copy_support_summary`), compute 5-axis radar scores/details, and push `blip:*` CustomEvents | `blip/gui/web_api.py`, `blip/gui/web_window.py` |
| Shared Tokens & Copy | Central palette tokens (`C`, `RGB`, `hex_to_rgb`) and plain-English UI/report copy | `blip/gui/theme.py`, `blip/gui/copy.py` |
| Legacy GUI Fallback | Optional Tkinter/`ttk` + Matplotlib fallback UI (`--tk`) | `blip/gui/app_window.py`, `blip/gui/styles.py` |
| Network & Discovery | Select real LAN/Wi-Fi adapter (skipping VPN/virtual NICs), cancelable sweep, ARP/MAC, rDNS, ICMP/`ping.exe`, private TCP port scan | `blip/core/scanner.py` |
| Offline OUI Lookup | Map normalized MAC prefixes to hardware vendors without internet access | `blip/core/oui_lookup.py` |
| 3-Hop Troubleshooter | Isolate PC adapter vs. Router/Gateway vs. ISP/DNS faults in plain English | `blip/core/troubleshooter.py` |
| Analysis & Security | Health Score (`90+`/`75–89`/`50–74`/`<50` + `<50%` critical-factor Fair cap), Activity Readiness, new-device diffing, risk-ranked port fixes, Top 3 Actions | `blip/core/analyzer.py` |
| Persistence | Store scan sessions, device measurements, normalized MAC profiles, and suppressed `expected_findings` with `PRAGMA table_info()` migrations | `blip/database/db_manager.py` |
| Reporting | Render self-contained HTML and print-ready `fpdf2` PDF Action Plan reports + plain-text tech support summary | `blip/reporting/report_generator.py`, `templates/report_template.html` |

## 3. Scan, Live Watch, and Troubleshooter sequences

All network operations execute in Python daemon threads outside the UI thread.
Progress updates, Live Watch ticks, port scan completions, and scan payloads are
pushed safely to the WebView via `window.evaluate_js(...)` (`emit_js`) as `blip:*`
`CustomEvent` notifications.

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

    User->>WebUI: Click Scan network
    WebUI->>Bridge: pywebview.api.start_scan()
    Bridge->>Worker: Start discovery thread (with cancel_event)
    Worker->>Scanner: get_local_network_info() + get_default_gateway()
    Scanner-->>Worker: Private LAN CIDR + Gateway IP
    Bridge-->>WebUI: CustomEvent blip:scan-started
    Worker->>Scanner: discover_devices(subnet, progress_cb, cancel_event)
    par Concurrent host checks
        Scanner->>Network: ICMP ping (or ping.exe fallback)
        Scanner->>Network: Read ARP table + offline OUI vendor lookup
        Scanner->>Network: Reverse DNS lookup
    end
    Scanner-->>Bridge: progress_cb(completed, total, active)
    Bridge-->>WebUI: CustomEvent blip:scan-progress
    Network-->>Scanner: Reachability and identity data
    Scanner-->>Worker: Device metrics (avg, max, loss, MAC, vendor)
    Worker->>DB: get_known_macs() & get_previous_scan_summary()
    Worker->>Analyzer: flag_new_devices() + classify_status() + generate_action_plan()
    Analyzer-->>Worker: Health Score, Readiness, New Devices, Priority Actions
    Worker->>DB: save_scan() & upsert_device_profiles()
    DB-->>Worker: Scan ID
    Worker-->>Bridge: _scan_payload() + _evaluate_radar() + build_insights()
    Bridge-->>WebUI: CustomEvent blip:scan-complete
    WebUI-->>User: Score ring, 5-axis radar, readiness, table, history & security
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
        string timestamp
        string subnet
        float duration_sec
        string started_at
        string network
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
        float avg_latency
        float max_latency
        float packet_loss
        string status
        string open_ports
        float latency_ms
        string vendor
        string device_role
        integer is_new
    }
    DEVICE_PROFILES {
        string mac_address PK
        string nickname
        string vendor
        string first_seen
        string last_seen
    }
    EXPECTED_FINDINGS {
        string finding_key PK
        string created_at
    }
```

- **`scans`** records session telemetry and overall `health_score` for
  scan-over-scan comparison, historical report previews (`get_scan_report`), and trend charts.
- **`devices`** stores per-scan metrics (retaining both `avg_latency` and
  `max_latency`), `vendor`, `device_role`, `is_new`, and JSON-encoded `open_ports`.
- **`device_profiles`** is keyed by normalized uppercase colon-separated `mac_address`
  so user nicknames persist across scans and unseen MACs can be flagged as `is_new`.
- **`expected_findings`** stores finding keys marked as expected by the user on the
  Security page (`mark_finding_expected`) so acknowledged advisories stay separated
  under the collapsed `Expected` section across restarts.

## 6. Threading and error-handling model

1. `web_api.py` launches daemon worker threads for subnet scans, 3-hop
   troubleshooting, Live Watch loops (`1s` or `2s` interval with 90-sample rolling buffer),
   and single/device TCP port scans.
2. Discovery uses a bounded `ThreadPoolExecutor` with a `threading.Event`
   cancellation flag checked between tasks.
3. ICMP permission failures automatically fall back to Windows `ping.exe`
   (`CREATE_NO_WINDOW`).
4. Disconnected adapters, DNS failures, timeouts, and missing ARP/rDNS entries
   return structured JSON objects with plain-English recovery guidance.
5. `web_window.py` guards `window.evaluate_js(...)` (`emit_js`) against window-close
   races and calls `api.shutdown()` to stop any active scan or Live Watch loop cleanly on exit.

## 7. OSI-layer mapping

| Layer | BLIP implementation |
|---|---|
| 7. Application | macOS-inspired `pywebview` UI, 3-hop DNS/ISP diagnosis, Jinja2 HTML / `fpdf2` PDF Action Plan reports, plain-English port fix guides |
| 6. Presentation | JSON bridge payloads, inline SVG Score Ring / 5-Axis Radar / Trend / Sparkline / Live Watch charts, latency range bars, Light/Dark themes |
| 5. Session | Scan IDs, timestamps, Live Watch sessions, baseline history, nickname & `expected_findings` persistence |
| 4. Transport | Threaded TCP `connect_ex()` port discovery and single-port `recheck_device_port()` mapped to plain-English risk advisories |
| 3. Network | Private IPv4 validation, LAN adapter selection, gateway/ISP ICMP reachability, avg/max/min latency, packet loss |
| 2. Data Link | `arp -a` + `psutil` MAC-address discovery, offline OUI vendor lookup, and device-type inference |
| 1. Physical | `psutil` adapter link-up/speed checks and disconnected-network recovery |

## 8. Automated test suite (`tests/`)

| Test file | Scope |
|---|---|
| `tests/test_scanner.py` | NIC filtering, private-subnet validation, discovery, ping fallback, ARP/OUI |
| `tests/test_analyzer.py` | Status thresholds, Health Score, critical-factor cap, Activity Readiness, action plans |
| `tests/test_database.py` | SQLite schema creation, `PRAGMA table_info()` migrations, MAC normalization, scan/profile CRUD |
| `tests/test_troubleshooter.py` | Gateway discovery (`route print` / `ipconfig`), 3-hop diagnostics, OUI lookup |
| `tests/test_reporting.py` | HTML/PDF generation, filename formatting, plain-text support summary |
| `tests/test_web_api.py` | `BlipWebApi` initial state, radar evaluation & stability spread, Live Watch, port re-check, historical reports |