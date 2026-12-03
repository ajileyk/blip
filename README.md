# BLIP

**Local-first Windows 11 network monitor, latency analyzer, and diagnostic reporter.**

BLIP discovers devices on your active private IPv4 subnet, isolates Wi-Fi vs. router vs. ISP faults in plain English, streams live latency checks, and exports self-contained HTML and PDF action reports—all in a 100% offline desktop interface powered by Python and `pywebview` (Edge WebView2).

[Quick Start](#quick-start) · [Features](#features) · [Architecture](#architecture) · [Requirements](#requirements-coverage) · [Testing](#testing)

---

## Highlights

- **Smart LAN Discovery** — Automatically selects your real Wi-Fi/Ethernet adapter while skipping VPN and virtual interfaces (`Radmin VPN`, `WSL`, `Hyper-V`, `VMware`, `VirtualBox`, `Tailscale`, `Docker`). Enforces strict private-IPv4 boundaries (`validate_scan_network`, `scan_ports`).
- **Plain-English Diagnostics** — Translates raw ICMP, ARP, rDNS, and TCP port metrics into a **0–100 Network Health Score**, a **5-axis breakdown** (`Speed`, `Stability`, `Packet loss`, `Device health`, `Security`), and **Activity Readiness** badges for video calls, gaming, streaming, and browsing.
- **1-Click 3-Hop Troubleshooter** — Pinpoints whether an issue sits at **Your Wi-Fi**, **Your router**, or **Internet / DNS** (`1.1.1.1` / `8.8.8.8` + `google.com`) with actionable next steps.
- **No Admin Privileges Required** — Uses `icmplib` with an automatic headless Windows `ping.exe` fallback (`CREATE_NO_WINDOW`) when raw sockets are restricted.
- **100% Offline UI** — Zero external CDNs or web fonts. Includes Light & Dark themes, inline SVG charts (Score Ring, 5-Axis Radar, Trend Comparison, Latency Range Bars, Live Watch), and a legacy `--tk` Tkinter fallback.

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
| **Dashboard** | Displays active local IP + CIDR range, **0–100 Health Score** ring, KPI tiles, **Activity Readiness** badges, **5-axis Network Health Summary** radar (with `?` explainer modal), scan-over-scan trend chart, **Insights**, and **Priority actions**. |
| **Devices** | Searchable, sortable device table showing custom nickname, hostname, OUI vendor, auto-tagged role (`This PC`, `Main Router`), inferred device type, IP/MAC, visual latency range bar, `Avg` / `Max` latency, `Packet loss %`, `NEW` badge, and inline rename dialog. |
| **Live Watch** | Continuous ~1.2s rolling latency monitor for any selected private host/router alongside the **1-click 3-hop Connection Check**. |
| **Security** | Scan-driven weak-connectivity alerts, unreachable-host advisories, newly seen device diffing, concurrent private-IPv4 TCP port checks (`High` / `Medium` / `Info` risk fixes), and baseline firewall/password habits. |
| **Reports** | Report preview, recent scan history, 1-click **Copy summary** to clipboard, and timestamped exports (`blip_report_YYYY-MM-DD_HH-MM-SS.pdf` / `.html`) with Executive Summary, 5-axis bars, ping table, security advisories, and glossary. |

---

## Architecture

BLIP follows a three-tier local architecture with strict separation between UI, networking, persistence, and reporting:

```text
blip/
├── main.py                         # CLI entry point (pywebview default, --tk fallback)
├── requirements.txt                # Runtime & test dependencies
├── blip/
│   ├── core/
│   │   ├── scanner.py              # NIC filtering, private subnet sweep, ping fallback, ARP, ports
│   │   ├── troubleshooter.py       # 3-hop adapter / gateway / ISP + DNS diagnostics
│   │   ├── analyzer.py             # Status classification, Health Score, Readiness, Security plans
│   │   └── oui_lookup.py           # Offline MAC-prefix vendor lookup table
│   ├── database/
│   │   └── db_manager.py           # SQLite scans, devices, & MAC-keyed device_profiles migrations
│   ├── gui/
│   │   ├── web_api.py              # Thread-safe JSON bridge & 5-axis radar evaluation
│   │   ├── web_window.py           # pywebview lifecycle & native Save dialog
│   │   ├── theme.py / copy.py      # Shared iOS color tokens & plain-English copy
│   │   ├── app_window.py           # Legacy Tkinter/Matplotlib fallback (--tk)
│   │   └── web/                    # Offline frontend (index.html, styles.css, app.js)
│   └── reporting/
│       └── report_generator.py     # Jinja2 HTML, A4 Portrait fpdf2 PDF, & clipboard summary
├── templates/
│   └── report_template.html        # Self-contained printable HTML report template
└── tests/                          # Automated pytest suite
```

### Tech Stack

- **Desktop & UI:** Python 3.11+, `pywebview` (Edge WebView2), offline HTML/CSS/SVG, Tkinter + Matplotlib (`--tk`)
- **Networking:** `psutil`, `icmplib`, `socket`, `ipaddress`, Windows `ping.exe` / `arp -a` / `route print`
- **Storage & Reporting:** `sqlite3`, `Jinja2`, `fpdf2`
- **Verification:** `pytest`, Wireshark (Chapter 4 ICMP/ARP/TCP captures)

---

## Testing

Compile-check all modules and run the unit/integration test suite:

```powershell
python -m compileall main.py blip tests
python -m pytest -v
```

---

## Requirements Coverage

<details>
<summary>View full FR-1 – FR-16 &amp; NFR checklist</summary>

- **FR-1:** Active local IPv4, mask, gateway, interface, and CIDR detection (skipping VPN/virtual NICs); rejects non-private scan targets.
- **FR-2:** Active host discovery with IP, hostname, MAC (`arp -a` + `psutil` local NIC MAC), offline OUI vendor lookup, role tags, device-type inference, and persistent custom nicknames.
- **FR-3 / FR-4:** On-demand subnet/host pinging reporting `hostname`, `IP`, `average latency`, `maximum latency`, `packet loss %`, and latency range bars.
- **FR-5:** Styled HTML/PDF reports with timestamp, Health Score (`0–100`), 5-axis breakdown, Priority actions, scan-over-scan comparison, ping table, and glossary.
- **FR-6:** Risk-ranked security recommendations covering weak connectivity, unreachable hosts, newly detected devices (`is_new`), open port fixes, firewall tips, and password reminders.
- **FR-7 / FR-8 / FR-9:** 5-page `pywebview` UI, Light/Dark themes, offline inline SVG visualizations, and color+glyph status badges (`Healthy`, `Slow`, `Unreachable`).
- **FR-10 / FR-11:** SQLite persistence (`scans`, `devices`, `device_profiles` with `PRAGMA table_info()` migrations) and HTML/PDF/clipboard exports.
- **FR-12 / FR-13 / FR-14:** Private-IPv4 TCP port scanner, 1-click 3-hop troubleshooter (sole external probe: `1.1.1.1`/`8.8.8.8` + `google.com`), `?` 5-axis help modal, and glossary.
- **FR-15 / FR-16:** Real-time Live Watch monitor, scan progress (`X / N hosts`), skeleton shimmer, mid-scan cancel, and threshold alert banners.
- **NFRs:** `< 60s` `/24` scan, background daemon threads with guarded `evaluate_js`, non-admin Windows 11 `ping.exe` fallback, and 100% offline frontend assets.

</details>

---

## Academic Credits

Developed for **CCS 234 – Networks and Communications** (November–December 2026)  
**West Visayas State University** – College of Information and Communications Technology (La Paz, Iloilo City)

- **Instructor:** Orlando Cabillos
- **Group 2 (BSCS4A-AI):** Myrrhea Belle Junsay · Kyla Elijah Ramiro · Meagelleine Rose Sionosa
