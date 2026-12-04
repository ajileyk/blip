BLIP - Local Network Monitor, Latency Analyzer & Action Reporter
==================================================================

Project Information
-------------------
Course      : CCS 234 - Networks and Communications (November-December 2026)
Institution : West Visayas State University - College of Information and
              Communications Technology (La Paz, Iloilo City)
Instructor  : Orlando Cabillos
Group 2     : BSCS4A-AI
Members     : Myrrhea Belle Junsay
              Kyla Elijah Ramiro
              Meagelleine Rose Sionosa

Overview
--------
BLIP is a 100% offline, local-first Windows 11 desktop application that scans
your active private IPv4 LAN/Wi-Fi subnet, translates latency and packet-loss
telemetry into plain-English health diagnostics, isolates adapter vs. router vs.
ISP faults, streams Live Watch latency graphs, and exports self-contained HTML
and A4 PDF action reports.

Key Features
------------
- Dashboard: Network Health Score (0-100 with critical-factor Fair cap),
  5-axis breakdown radar & weakest-first factor rows, Activity Readiness,
  Score & latency trend chart, rule-based Insights, and 1-click 3-hop
  connection troubleshooting (Adapter / Router / 1.1.1.1-8.8.8.8 + DNS).
- Devices: Searchable, sortable, filtered device table with latency range bars,
  ARP/psutil MAC discovery (with multicast filtering and randomized Wi-Fi MAC
  detection), offline IEEE MA-L/MA-M/MA-S OUI vendor lookup, persistent custom
  nicknames and vendor overrides, and a docked Device Inspector showing scanned
  open ports immediately.
- Live Watch: Real-time 1s/2s ICMP monitoring chart (up to 90 samples,
  100 ms threshold line, Min/Avg/Max/Loss stats) plus an inline Ping once table.
- Reports: Historical scan list (newest-first, defaulted to the latest scan)
  with sparkline preview, Priority actions, scan-over-scan comparisons, Copy
  summary, Export HTML, and Export PDF.
- Security: Automatic multi-device port sweep on scans, toolbar "All devices"
  filter + Rescan ports, plain-English risk advisories, New device alerts,
  Expected-finding suppression, and Re-check port.
- Controls: Light/Dark appearance toggle, keyboard navigation, and Clear
  results reset with confirmation dialog.

Prerequisites
-------------
- OS      : Windows 11 (uses built-in Microsoft Edge WebView2 runtime;
            no Administrator privileges required)
- Python  : Python 3.11 or newer (tested on Python 3.13)

Installation & Running
----------------------
1. Open PowerShell in the repository root folder (`blip/`).
2. Create and activate a virtual environment:
      python -m venv .venv
      .\.venv\Scripts\Activate.ps1
   (If PowerShell blocks script activation, run once:
    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)
3. Install dependencies:
      python -m pip install -r requirements.txt
4. Launch BLIP (pywebview desktop UI):
      python main.py

Running Automated Verification
------------------------------
Bytecode check and full pytest suite:
   python -m compileall main.py blip tests
   python -m pytest

Packaging & Portability Notes
-----------------------------
- Source checkouts and PyInstaller bundles resolve bundled read-only assets
  (`blip/gui/web/`, `templates/`, `blip/data/`) via `blip/core/paths.py`
  (`get_resource_root()`), while `blip_history.db` is stored in `get_data_root()`.
- Arbitrary scanning and port probing strictly enforce private IPv4 bounds
  (`validate_scan_network`, `scan_ports`); only `run_quick_troubleshoot()`
  contacts fixed external endpoints (`1.1.1.1`/`8.8.8.8` + `google.com`).
- If freezing into a standalone executable (see `build_exe.ps1`), bundle
  `blip/gui/web`, `templates`, and `blip/data` (`--add-data "blip/data;blip/data"`,
  plus optional `assets`) so offline IEEE OUI vendor lookup works inside the
  executable, and run from a user-writable folder (do not install directly
  into a read-only directory such as `C:\Program Files` unless redirecting
  database writes to `%LOCALAPPDATA%`).
