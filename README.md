# BLIP

**Local-first Windows 11 network monitor, latency analyzer, and diagnostic reporter.**

BLIP discovers devices on your active private IPv4 subnet, isolates PC vs. router vs. ISP faults in plain English, streams live latency checks, and exports self-contained HTML and PDF action reports—all in a 100% offline desktop interface powered by Python and `pywebview` (Edge WebView2).

[Quick Start](#quick-start) · [Features](#features) · [Architecture](#architecture) · [Requirements](#requirements-coverage) · [Testing](#testing)

---

## Highlights

- **Offline Desktop Interface** — Clean 5-page desktop app with Light & Dark themes, inline SVG charts, keyboard navigation, and a legacy `--tk` Tkinter fallback.
- **Smart LAN Discovery & Port Sweep** — Selects your real Wi-Fi/Ethernet adapter while deprioritizing VPN and virtual interfaces (`Radmin VPN`, `WSL`, `Hyper-V`, `VMware`, `VirtualBox`, `Tailscale`, `Docker`). Enforces strict private-IPv4 boundaries (`validate_scan_network`, `scan_ports`), resolves hardware vendors offline from a prebuilt IEEE MA-L/MA-M/MA-S OUI registry (`blip/data/oui.json`), and automatically sweeps common TCP ports across active devices (`scan_all_device_ports`).
- **Canonical Ground-Truth Diagnostics** — Evaluates every scan once via `evaluate_scan_ground_truth()` into a shared **0–100 Network Health Score** (`90–100` Excellent, `75–89` Good, `50–74` Fair, `0–49` Poor, capped at Fair if any factor falls below `50%`, capped on self-only or WAN-down scans, and `0` with `None` latencies when unreachable), a **5-axis breakdown** (`Speed`, `Stability`, `Packet loss`, `Device health`, `Security`), and **Activity Readiness** badges.
- **1-Click 3-Hop Troubleshooter** — Pinpoints adapter, router, ISP (`1.1.1.1` / `8.8.8.8`), and DNS (`google.com`) status using LAN-scoped gateway detection (avoiding VPN gateways such as Radmin `26.0.0.1`) and non-contradictory reporting when internet probes pass while a router blocks ICMP pings.
- **No Admin Privileges Required** — Uses `icmplib` with an automatic headless Windows `ping.exe` fallback (`CREATE_NO_WINDOW`) when raw sockets are restricted.

---

## Quick Start

### Prerequisites

- **Windows 11** (uses the built-in Microsoft Edge WebView2 runtime; no Admin rights needed)
- **Python 3.11+** (tested on 3.12–3.13)

### Setup & Run

```powershell
git clone <your-repo-url>
cd blip

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

python main.py
```

> If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry `.\.venv\Scripts\Activate.ps1`.

Launch the legacy Tkinter fallback UI if needed:

```powershell
python main.py --tk
```

---

## Features

| View | What It Does |
|---|---|
| **Dashboard** | **Network health** card (score ring, status label, delta chip, verdict, `Devices / Avg / Max / Loss` strip, and **Activity readiness**), **Score breakdown** card (5-axis Radar, `?` score guide, weakest-first factor list), **Score & latency trend** chart, **Insights**, and **Quick connection check** (1-click 3-hop troubleshooter). |
| **Devices** | Searchable, sortable, filtered (`All`, `Healthy`, `Slow`, `Unreachable`, `New`) table with latency range bars, device-type icons, offline IEEE OUI + randomized Wi-Fi MAC labels, persistent nicknames & vendor overrides, and a **Device inspector** drawer (immediately showing scanned `open_ports` plus `Rescan ports`, `Open in Live Watch`, details, and history). |
| **Live Watch** | Responsive `ResizeObserver` live latency chart (`1s` / `2s` intervals, up to 90 samples, hover readout, `100 ms` threshold line), Main Router preselection, `Avg / Max / Min / Loss` stats, and an inline **Ping once** table. |
| **Reports** | Clickable **Scan history** with score sparkline defaulting to the newest scan (`get_scan_report()`), full-width report preview (`Priority actions`, `Devices summary`, `Network details`, glossary), plus **Copy summary**, **Export HTML**, and **Export PDF** (`blip_report_YYYY-MM-DD_HH-MM-SS.pdf` / `.html`). |
| **Security** | Toolbar device filter (`All devices` or specific host) + **Rescan ports** (`rescan_all_ports()`), severity filter (`All`, `High`, `Medium`, `Info`), grouped findings, **New devices** quick Name/Trust actions, collapsed **Expected** (`expected_findings` persistence) and **General recommendations**, plus a detail panel with **Re-check port**. |

---

## Architecture

BLIP follows a three-tier local architecture with strict separation between UI, networking, persistence, and reporting:

```text
blip/
├── main.py                         # CLI entry point (pywebview default, --tk fallback)
├── build_exe.ps1                   # PyInstaller packaging helper (--add-data "blip/data;blip/data")
├── requirements.txt                # Runtime & test dependencies
├── blip/
│   ├── core/
│   │   ├── paths.py                # PyInstaller-safe resource root vs. writable data root
│   │   ├── scanner.py              # NIC filtering, private subnet sweep, ping fallback, ARP, concurrent port sweep
│   │   ├── troubleshooter.py       # LAN-scoped gateway detection + 3-hop adapter/gateway/ISP/DNS diagnostics
│   │   ├── analyzer.py             # Canonical evaluate_scan_ground_truth(), Health Score, Readiness, Security plans
│   │   └── oui_lookup.py           # Offline longest-prefix (9/7/6) OUI, multicast & randomized-MAC classifier
│   ├── data/
│   │   └── oui.json                # Prebuilt offline IEEE MA-L / MA-M / MA-S OUI registry + build date
│   ├── database/
│   │   └── db_manager.py           # SQLite scans, devices, device_profiles (nicknames/vendor overrides), expected_findings
│   ├── gui/
│   │   ├── web_api.py              # Thread-safe JSON bridge, canonical ground-truth sync, live watch & reports API
│   │   ├── web_window.py           # pywebview lifecycle (1280×800, min 1100×700) & Save dialog
│   │   ├── theme.py / copy.py      # Shared color tokens & plain-English copy
│   │   ├── app_window.py           # Legacy Tkinter/Matplotlib fallback (--tk)
│   │   ├── styles.py               # Legacy Tkinter styles (--tk)
│   │   └── web/                    # Offline frontend (index.html, styles.css, app.js)
│   └── reporting/
│       └── report_generator.py     # Jinja2 HTML, A4 Portrait fpdf2 PDF, & clipboard summary
├── templates/
│   └── report_template.html        # Self-contained printable HTML report template
├── tools/
│   └── update_oui.py               # Dev-only IEEE OUI CSV -> blip/data/oui.json builder (never run at runtime)
└── tests/                          # Automated pytest suite
    ├── test_scanner.py
    ├── test_analyzer.py
    ├── test_oui_lookup.py
    ├── test_database.py
    ├── test_troubleshooter.py
    ├── test_reporting.py
    └── test_web_api.py
```

### Tech Stack & Packaging

- **Desktop & UI:** Python 3.11+, `pywebview` (Edge WebView2), offline HTML/CSS/SVG, Tkinter + Matplotlib (`--tk`)
- **Networking:** `psutil`, `icmplib`, `socket`, `ipaddress`, Windows `ping.exe` / `arp -a` / `route print -4 0.0.0.0` / `ipconfig`
- **Storage & Reporting:** `sqlite3`, `Jinja2`, `fpdf2`
- **Packaging:** `blip/core/paths.py` separates read-only assets (`get_resource_root()`) from writable database storage (`get_data_root()`). Use `.\build_exe.ps1` (which includes `--add-data "blip/data;blip/data"`, `blip/gui/web`, and `templates`) to freeze a standalone executable.
- **Verification:** `pytest`

---

## Testing

Compile-check all modules and run the automated `pytest` suite (`test_scanner.py`, `test_analyzer.py`, `test_oui_lookup.py`, `test_database.py`, `test_troubleshooter.py`, `test_reporting.py`, `test_web_api.py`):

```powershell
python -m compileall -q main.py blip tests
python -m pytest -v
```

---

## Requirements Coverage

<details>
<summary>View full FR-1 – FR-16 &amp; NFR checklist</summary>

- **FR-1:** Active local IPv4, mask, gateway (`route print -4 0.0.0.0` matching active LAN IP + adapter-scoped `ipconfig` fallback, skipping VPN gateways like `26.0.0.1`), interface, and CIDR detection (skipping VPN/virtual NICs); rejects non-private scan targets via `validate_scan_network()`.
- **FR-2:** Active host discovery with IP, hostname, normalized colon-MAC (`arp -a` + `psutil` local NIC MAC with multicast `0x01` filtering), offline longest-prefix (`9 -> 7 -> 6`) IEEE OUI vendor lookup, randomized-MAC (`0x02`) detection, role tags (`This PC`, `Main Router`), device-type inference, and persistent custom nicknames & vendor overrides (`device_profiles`).
- **FR-3 / FR-4:** On-demand subnet/host pinging reporting `hostname`, `IP`, `average latency`, `maximum latency`, `packet loss %`, and latency range bars (keeping `None` latencies as `"—"`, never `0 ms`).
- **FR-5:** Styled HTML/PDF reports generated from the canonical `evaluate_scan_ground_truth()` payload with timestamp, Health Score (`0–100`), 5-axis breakdown, Priority actions, scan-over-scan comparison, `Devices summary`, `Network details`, and glossary.
- **FR-6:** Canonical risk-ranked security findings covering weak connectivity, unreachable hosts, WAN/DNS faults, newly detected devices (`is_new`), open port fixes (auto-populated during scan), `expected_findings` suppression/restoration, and firewall/password guidance.
- **FR-7 / FR-8 / FR-9:** 5-page `pywebview` UI, Light/Dark themes, offline inline SVG charts, unified Health Score (`90+/75-89/50-74/<50` + `<50%` critical-factor, self-only, and WAN-down caps), and semantic status indicators (`Healthy`, `Slow`, `Unreachable`).
- **FR-10 / FR-11:** SQLite persistence (`scans` including `wan_reachable`/`dns_resolved`/`fault_layer`, `devices`, `device_profiles` including `vendor_override`, `expected_findings` with `PRAGMA table_info()` migrations) and HTML/PDF/clipboard exports.
- **FR-12 / FR-13 / FR-14:** Concurrent private-IPv4 multi-device TCP port sweep (`scan_all_device_ports()`), Security device filter (`All devices`) + `rescan_all_ports()` (`Rescan ports`) + single-port `recheck_device_port()`, LAN-scoped 3-hop troubleshooter (with non-contradictory ICMP-blocked router verdict; sole external probe: `1.1.1.1`/`8.8.8.8` + `google.com`), `?` anchored score popover, and glossary.
- **FR-15 / FR-16:** Real-time `ResizeObserver` Live Watch monitor (`1s`/`2s` + one-off `Ping once`), scan progress (`X / N hosts`), geometry-matched skeleton shimmer, mid-scan cancel, and threshold alert banners.
- **NFRs:** `< 60s` `/24` scan, background daemon threads with guarded `evaluate_js` (`emit_js`), non-admin Windows 11 `ping.exe` fallback, and 100% offline frontend assets.

</details>

---

## Academic Credits

Developed for **CCS 234 – Networks and Communications** (November–December 2026)  
**West Visayas State University** – College of Information and Communications Technology (La Paz, Iloilo City)

- **Instructor:** Orlando Cabillos
- **Group 2 (BSCS4A-AI):** Myrrhea Belle Junsay · Kyla Elijah Ramiro · Meagelleine Rose Sionosa
