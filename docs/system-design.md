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
    Scanner["Scanner & Troubleshooter<br/>psutil - socket - ipaddress - route/ipconfig<br/>icmplib + ping.exe fallback - arp -a - OUI + port sweep"]
    Analyzer["Canonical Ground-Truth Analyzer<br/>evaluate_scan_ground_truth() - Critical/Self/WAN Caps<br/>Activity Readiness - New-Device Diff - Port Advisor"]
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
| Application entry point | Initialize DB and launch `pywebview` (or `--tk` fallback) | `main.py`, `build_exe.ps1` |
| Bundle & Data Paths | Resolve read-only assets (`get_resource_root()`) vs. writable DB directory (`get_data_root()`) for source checkouts and PyInstaller bundles (`--add-data "blip/data;blip/data"`) | `blip/core/paths.py` |
| Desktop Web UI | Fixed 3-region macOS shell + status bar, 5 pages (`Dashboard`, `Devices`, `Live Watch`, `Reports`, `Security`), Light/Dark themes, SVG Radar/Trend/Ring/Sparkline/Live Watch charts, mutually exclusive in-flow skeletons, and accessible dialogs/popovers | `blip/gui/web/` (`index.html`, `styles.css`, `app.js`) |
| Python ↔ JS Bridge | Expose JSON-safe `BlipWebApi` methods (`get_initial_state`, `start_scan`, `cancel_scan`, `run_troubleshoot`, `rename_device`, `set_device_vendor`, `get_device_history`, `start_live_watch`, `stop_live_watch`, `ping_single_device`, `scan_device_ports`, `rescan_all_ports`, `mark_finding_expected`, `recheck_device_port`, `get_scan_report`, `export_html`, `export_pdf`, `copy_support_summary`, `clear_results`), synchronize canonical ground truth, and push `blip:*` CustomEvents | `blip/gui/web_api.py`, `blip/gui/web_window.py` |
| Shared Tokens & Copy | Central palette tokens (`C`, `RGB`, `hex_to_rgb`) and plain-English UI/report copy | `blip/gui/theme.py`, `blip/gui/copy.py` |
| Legacy GUI Fallback | Optional Tkinter/`ttk` + Matplotlib fallback UI (`--tk`) | `blip/gui/app_window.py`, `blip/gui/styles.py` |
| Network & Discovery | Select real LAN/Wi-Fi adapter (skipping VPN/virtual NICs), cancelable sweep, ARP/MAC (filtering multicast/broadcast), rDNS, ICMP/`ping.exe`, private TCP port scan + concurrent multi-device `scan_all_device_ports()` | `blip/core/scanner.py` |
| Offline OUI Registry | Longest-prefix (`9 -> 7 -> 6`: MA-S/MA-M/MA-L) lookup from prebuilt `blip/data/oui.json`, multicast (`0x01`) check before randomized/private Wi-Fi MAC (`0x02`) detection, user override support, and registry metadata (`get_oui_registry_meta()`); rebuilt dev-only via `tools/update_oui.py` | `blip/core/oui_lookup.py`, `blip/data/oui.json`, `tools/update_oui.py` |
| 3-Hop Troubleshooter | LAN-scoped `get_default_gateway()` (`route print -4 0.0.0.0` matching `local_info.ip_address` lowest metric + adapter-scoped `ipconfig` fallback, skipping VPN gateways like `26.0.0.1`), `probe_wan_connectivity()`, and non-contradictory Hop-2 ICMP-blocked verdict when Hop 3 succeeds | `blip/core/troubleshooter.py` |
| Analysis & Security | Canonical `evaluate_scan_ground_truth()` pipeline shared across UI & exports: Health Score (`90+`/`75–89`/`50–74`/`<50` + `<50%` critical-factor Fair cap, empty/unreachable `0` score + `None` latencies, self-only cap, LAN-OK/WAN-down cap), Activity Readiness, new-device diffing, risk-ranked port fixes, Top 3 Actions | `blip/core/analyzer.py` |
| Persistence | Store scan sessions (including `wan_reachable`, `dns_resolved`, `fault_layer`), device measurements (`update_scan_device_ports()`), normalized MAC profiles (`nickname`, `vendor_override`), and suppressed `expected_findings` with `PRAGMA table_info()` migrations | `blip/database/db_manager.py` |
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
    Worker->>Scanner: get_local_network_info()
    Scanner-->>Worker: Private LAN CIDR + Interface
    Bridge-->>WebUI: CustomEvent blip:scan-started
    Worker->>Scanner: discover_devices(subnet, progress_cb, cancel_event)
    par Concurrent host checks
        Scanner->>Network: ICMP ping (or ping.exe fallback)
        Scanner->>Network: Read ARP table + offline IEEE OUI vendor/MAC classification
        Scanner->>Network: Reverse DNS lookup
    end
    Scanner-->>Bridge: progress_cb(completed, total, active)
    Bridge-->>WebUI: CustomEvent blip:scan-progress
    Network-->>Scanner: Reachability and identity data
    Scanner-->>Worker: Device metrics (avg, max, loss, MAC, vendor, source)
    Worker->>Scanner: scan_all_device_ports(devices, cancel_event, progress_cb)
    Scanner-->>Worker: open_ports populated on reachable devices
    Worker->>Scanner: probe_wan_connectivity()
    Worker->>DB: get_known_macs(), profiles, expected_findings & previous_summary
    Worker->>Analyzer: evaluate_scan_ground_truth(devices, previous_summary, expected_findings, wan_status)
    Analyzer-->>Worker: Canonical Health Score, Radar, Readiness, Security Findings, Insights
    Worker->>DB: save_scan() & upsert_device_profiles()
    DB-->>Worker: Scan ID
    Worker-->>Bridge: _scan_payload() (newest scan selected for Reports)
    Bridge-->>WebUI: CustomEvent blip:scan-complete
    WebUI-->>User: Score ring, 5-axis radar, readiness, devices, history & security
```

On the **Security** page, findings from the automatic port sweep and scan are filterable by severity (`All`, `High`, `Medium`, `Info`) and by device (`All devices` or an individual host). Clicking **Rescan ports** invokes `rescan_all_ports(device_ip=None)` to re-sweep reachable hosts (or the selected device), update SQLite `devices.open_ports`, re-run `evaluate_scan_ground_truth()`, and refresh Dashboard, Devices Inspector, Security, and Reports together. Inside the detail panel, **Re-check port** (`recheck_device_port()`) and **Mark as expected** / **Restore finding** (`mark_finding_expected()`) remain available with live Security axis and Health Score recalculation.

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
        integer wan_reachable
        integer dns_resolved
        string fault_layer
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
        string vendor_override
        string first_seen
        string last_seen
    }
    EXPECTED_FINDINGS {
        string finding_key PK
        string created_at
    }
```

- **`scans`** records session telemetry, overall `health_score`, and WAN/DNS probe columns (`wan_reachable`, `dns_resolved`, `fault_layer`) for scan-over-scan comparison, historical report previews (`get_scan_report`), and trend charts.
- **`devices`** stores per-scan metrics (preserving `avg_latency` and `max_latency` as `NULL` / `None` when unreachable), `vendor`, `device_role`, `is_new`, and JSON-encoded `open_ports` populated automatically on reachable hosts via `scan_all_device_ports()` and updated via `update_scan_device_ports()`.
- **`device_profiles`** is keyed by normalized uppercase colon-separated `mac_address` so user nicknames and `vendor_override` values persist across scans and unseen MACs can be flagged as `is_new`.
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

6. `blip/core/paths.py` resolves read-only bundled directories (`blip/gui/web/`, `templates/`, `blip/data/`) via `get_resource_root()` and writable SQLite storage via `get_data_root()`; `build_exe.ps1` packages frozen binaries with `--add-data "blip/data;blip/data"`.

## 7. OSI-layer mapping

| Layer | BLIP implementation |
|---|---|
| 7. Application | macOS-inspired `pywebview` UI, 3-hop DNS/ISP diagnosis, Jinja2 HTML / `fpdf2` PDF Action Plan reports, plain-English port fix guides |
| 6. Presentation | JSON bridge payloads, inline SVG Score Ring / 5-Axis Radar / Trend / Sparkline / Live Watch charts, latency range bars, Light/Dark themes |
| 5. Session | Scan IDs, timestamps, Live Watch sessions, baseline history, nickname, `vendor_override` & `expected_findings` persistence |
| 4. Transport | Concurrent multi-device `scan_all_device_ports()`, private TCP `connect_ex()` port discovery, `rescan_all_ports()`, and single-port `recheck_device_port()` mapped to plain-English risk advisories |
| 3. Network | Private IPv4 validation, LAN adapter selection, LAN-scoped gateway detection (`route print -4 0.0.0.0` / `ipconfig`), gateway/ISP ICMP reachability, avg/max/min latency, packet loss |
| 2. Data Link | `arp -a` + `psutil` MAC-address discovery (multicast `0x01` filtering, randomized `0x02` detection), offline longest-prefix (`9/7/6`) IEEE OUI lookup (`blip/data/oui.json`), and device-type inference |
| 1. Physical | `psutil` adapter link-up/speed checks and disconnected-network recovery |

## 8. Automated test suite (`tests/`)

| Test file | Scope |
|---|---|
| `tests/test_scanner.py` | NIC filtering, private-subnet validation, discovery, Windows `<1ms` ping fallback, unreachable `None` latencies, `scan_all_device_ports()` concurrency/cancel/skip behavior |
| `tests/test_analyzer.py` | Status thresholds, `evaluate_scan_ground_truth()`, Health Score, critical-factor / self-only / WAN-down caps, empty/unreachable zero-score invariants, Activity Readiness, action plans |
| `tests/test_oui_lookup.py` | Multicast (`0x01`) before randomized (`0x02`) MAC checks, `9 -> 7 -> 6` longest prefix lookup, `vendor_override` precedence, missing-registry fallback, `scan_ports`/DB migration/`infer_device_type()` & `tools/update_oui.clean_vendor_name()` |
| `tests/test_database.py` | SQLite schema creation, `PRAGMA table_info()` migrations (`vendor_override`, WAN columns), MAC normalization, unreachable `None` persistence, scan/profile CRUD, `clear_all_data()` |
| `tests/test_troubleshooter.py` | LAN-scoped gateway discovery (`route print -4 0.0.0.0` ignoring VPNs like `26.0.0.1` + `ipconfig` fallback), `probe_wan_connectivity()`, 3-hop diagnostics, non-contradictory Hop-2 ICMP-blocked verdict |
| `tests/test_reporting.py` | HTML/PDF generation, unreachable `"—"` formatting, WAN-down `Fair` score cap, filename formatting, plain-text support summary |
| `tests/test_web_api.py` | `BlipWebApi` initial state, canonical radar/ground-truth sync across port sweep / `rescan_all_ports()` / `recheck_device_port()` / `mark_finding_expected()` / `rename_device()` / `run_troubleshoot()`, Live Watch & `ping_single_device()` target handling, historical reports, `clear_results()` |