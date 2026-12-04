# BLIP Final Audit Report

**Audit Date:** 2026-12-04  
**Version Audited:** `0.1.0` (`blip/__init__.py`)  
**Runtime Target & Verified Interpreter:** Windows 11 (`win32`), Python 3.11+ (compiled and tested on CPython `3.13.7`, `pytest 9.2.0`)  
**Scope:** Full static inspection of backend, database, reporting, GUI bridge/window, frontend, and test suite, followed by automated verification (`compileall` + `pytest -v`). Live physical LAN scans, hardware ping timings, packet captures, and packaged frozen `.exe` runs were not executed in this session and are marked `[PENDING LIVE CAPTURE]`.

---

## 1. Executive Summary

BLIP is a local-first Windows 11 desktop network monitoring application structured in three decoupled layers:

1. **Core Networking & Diagnostics (`blip/core/`):** Private-IPv4 adapter detection (`psutil` + UDP route probing, deprioritizing VPN/virtual adapters), concurrent ICMP discovery (`icmplib` with headless Windows `ping.exe` fallback via `CREATE_NO_WINDOW`), ARP/OUI vendor enrichment (`arp -a` + `psutil.AF_LINK` + offline IEEE OUI map), private-only TCP port scanning (`scan_ports`), plain-English scoring (`calculate_network_health`, `generate_action_plan`), and a 3-hop troubleshooter (`run_quick_troubleshoot`).
2. **Persistence & Reporting (`blip/database/`, `blip/reporting/`, `templates/`):** SQLite storage (`blip_history.db`) with `PRAGMA table_info()` schema migrations, normalized MAC `device_profiles` nicknames, `expected_findings` suppression, historical report snapshots, self-contained HTML reports (`Jinja2` autoescape), A4 Portrait PDF reports (`fpdf2`), and plain-text clipboard summaries (`format_support_summary`).
3. **Desktop Presentation (`blip/gui/`):** Primary `pywebview` (Edge WebView2) offline HTML/CSS/SVG desktop interface bridged via JSON-safe `BlipWebApi` (`_ApiController`) and guarded `evaluate_js` (`emit_js`), plus an intact `--tk` Tkinter/Matplotlib fallback (`BlipApp`).

During this audit and follow-up remediation passes on the current branch, the previously identified packaging and ground-truth gaps were closed—including `blip/core/paths.py`, the prebuilt offline IEEE OUI registry (`blip/data/oui.json`), LAN-scoped gateway resolution (`route print -4 0.0.0.0` + `ipconfig`), canonical `evaluate_scan_ground_truth()` unification, automatic multi-device `scan_all_device_ports()` sweeps, stacked-skeleton CSS/JS fixes, and full edge-case/UI regression coverage—and all **106 automated tests** compile cleanly and pass.

---

## 2. Module & Symbol Inventory

| File | Audit Presence | Primary Responsibilities & Key Symbols |
|---|---|---|
| `main.py` | Verified | CLI entry point (`main(argv)`): initializes SQLite DB (`blip_history.db`), launches `launch_web_window()` by default or `BlipApp` with `--tk`. |
| `blip/__init__.py` | Verified | Package metadata (`__version__ = "0.1.0"`). |
| `requirements.txt` | Verified | Dependencies: `psutil>=5.9`, `icmplib>=3.0`, `jinja2>=3.1`, `fpdf2>=2.7`, `matplotlib>=3.7`, `pytest>=8.0`, `pywebview`. |
| `blip/core/paths.py` | Verified | PyInstaller-safe resource/data path resolution (`get_resource_root()`, `get_data_root()`). |
| `build_exe.ps1` | Verified | PyInstaller build script bundling `blip/gui/web`, `templates`, and `--add-data "blip/data;blip/data"`. |
| `blip/core/scanner.py` | Verified | `NetworkInfo`, `validate_scan_network`, `get_local_network_info` (with thread-local gateway reentrancy guard), `ping_host`, `ping_metrics`, `arp_lookup` (multicast filtering), `_local_mac_addresses`, `discover_devices`, `scan_ports`, `scan_all_device_ports`. |
| `blip/core/oui_lookup.py` | Verified | Longest-prefix (`9 -> 7 -> 6`) IEEE OUI loader (`blip/data/oui.json`), `lookup_vendor_info()`, `lookup_vendor()`, `get_oui_registry_meta()`, multicast (`0x01`) & randomized-MAC (`0x02`) detection, `user_override` precedence. |
| `blip/data/oui.json` & `tools/update_oui.py` | Verified | Prebuilt offline IEEE MA-L / MA-M / MA-S OUI registry JSON plus dev-only CSV generator script (`clean_vendor_name()`, `parse_ieee_csv()`, strict TLS CA store loading; never run at runtime). |
| `blip/core/troubleshooter.py` | Verified | LAN-scoped `get_default_gateway` (`route print -4 0.0.0.0` matching `local_info.ip_address` lowest metric + adapter-scoped `ipconfig` fallback skipping VPN gateways), `_check_adapter` (filtering virtual NICs), `probe_wan_connectivity`, `run_quick_troubleshoot` (with non-contradictory Hop-2 ICMP-blocked guard). |
| `blip/core/analyzer.py` | Verified | Canonical `evaluate_scan_ground_truth()`, `classify_status`, `calculate_statistics`, `security_recommendations`, `calculate_network_health` (critical-factor, self-only, and WAN/DNS caps; empty/unreachable zero score), `score_band`, `apply_critical_factor_cap`, `flag_new_devices`, `analyze_open_ports`, `infer_device_type`, `resolve_device_name`, `generate_action_plan`. |
| `blip/database/db_manager.py` | Verified | `DatabaseManager`: schema creation + `_add_missing_columns()` (`PRAGMA table_info()`), `save_scan` (with `wan_reachable`/`dns_resolved`/`fault_layer`), `latest_scan`, `scan_history`, `get_scan_by_id`, `get_known_macs`, `get_nicknames`, `set_device_nickname`, `get_vendor_overrides`, `set_device_vendor`, `upsert_device_profiles`, `update_scan_device_ports`, `get_previous_scan_summary`, `get_previous_scan_for`, `get_expected_findings`, `set_finding_expected`, `clear_all_data`, `normalize_mac`. |
| `blip/reporting/report_generator.py` | Verified | `generate_html_report`, `generate_pdf_report`, `_BlipReportPDF`, `_pdf_text`, `_report_context`, `default_report_filename`, `format_support_summary`. |
| `templates/report_template.html` | Verified | Offline printable HTML/CSS report template with `@media print` guards, zero external URLs, base64 logo or inline SVG fallback. |
| `blip/gui/theme.py` | Verified | Framework-free color tokens `C`, `RGB`, `SP`, `hex_to_rgb`. |
| `blip/gui/copy.py` | Verified | Framework-free UI/report copy (`BUTTONS`, `TROUBLESHOOTER_STEPPER_LABELS`, `TECHNICAL_HELP`, `HELP_ITEMS`, `EMPTY_STATES`, `ERROR_MESSAGES`, `LOADING_MESSAGES`). |
| `blip/gui/web_api.py` | Verified | `_ApiController` & slotted JSON-safe `BlipWebApi`, canonical `evaluate_scan_ground_truth()` sync across Dashboard/Devices/Security/Reports, `set_device_vendor`, `rescan_all_ports`, `recheck_device_port`, scan/troubleshoot/Live Watch/port-scan daemon workers, `get_scan_report`, `mark_finding_expected`, `clear_results`, exports, clipboard helper. |
| `blip/gui/web_window.py` | Verified | `launch_web_window` (`1280×800`, min `1100×700`), guarded `emit_js`, `save_file_dialog`, `on_closing` shutdown hook. |
| `blip/gui/web/` (`index.html`, `styles.css`, `app.js`) | Verified | 100% offline 5-page desktop UI, inline SVG icons/charts, mutually exclusive scan skeletons, Security `"All devices"` filter + `"Rescan ports"`, newest-first Reports default selection, Inspector vendor override, Light/Dark themes, accessible dialogs/popovers. |
| `blip/gui/app_window.py` & `styles.py` | Verified | Legacy Tkinter/Matplotlib fallback (`BlipApp`, `_on_close`, DPI scaling `dp`). |
| `tests/` | Verified | `test_analyzer.py`, `test_database.py`, `test_oui_lookup.py`, `test_reporting.py`, `test_scanner.py`, `test_troubleshooter.py`, `test_web_api.py`. |

---

## 3. Backend & Functionality Audit Results

| Audit Area | Status | Findings, Exact Citations & Fixes Applied |
|---|---|---|
| **1. Discovery & Networking**<br>(`scanner.py`, `oui_lookup.py`) | **FIXED** / **PASS** | **Verified:** `get_local_network_info()` probes `1.1.1.1:80` / gateway route via UDP socket, rejects loopback/APIPA via `_private_ipv4_address()`, skips `isup=False`, and deprioritizes 16 VPN/virtual keywords (`radmin`, `vpn`, `virtual`, `hamachi`, `tailscale`, `zerotier`, `wireguard`, `openvpn`, `vethernet`, `hyper-v`, `wsl`, `vmware`, `virtualbox`, `docker`, `bluetooth`, `loopback`). `scan_ports()` enforces private non-loopback/link-local/unspecified/multicast IPv4. `ping_host()` falls back from `icmplib(privileged=False)` to headless `ping.exe` (`CREATE_NO_WINDOW`). `discover_devices()` supports `cancel_event`, guards `progress_cb` against `RuntimeError`, merges `_local_mac_addresses()` (`psutil.AF_LINK`) + `arp_lookup()` (`arp -a`) normalized to uppercase colons, computes `avg_latency_ms` / `max_latency_ms` / `packet_loss_pct`, runs `lookup_vendor()`, and assigns `This PC` / `Main Router` / `Local Device`.<br>**Fixed in audit:** (a) `_is_private_network()` in `blip/core/scanner.py` lacked `not network.is_unspecified and not network.is_multicast`, allowing multicast/unspecified ranges under strict check inconsistency; aligned with `scan_ports()`. (b) `discover_devices()` previously ran `arp_lookup()` only *before* pinging hosts; added a post-sweep refresh when any responding host still has `mac_address == "Unknown"` so newly woken LAN hosts resolve MAC/vendor on the first scan.<br>**Live Check:** Physical `/24` discovery timing and live NIC capture `[PENDING LIVE CAPTURE]`. |
| **2. 3-Hop Troubleshooter**<br>(`troubleshooter.py`) | **FIXED** / **PASS** | **Verified:** `get_default_gateway()` resolves active LAN info via `get_local_network_info()`, parses Windows `route print -4 0.0.0.0` matching `local_info.ip_address` (lowest metric), falls back to non-virtual `ipconfig` adapter/subnet matching (rejecting VPN gateways such as Radmin `26.0.0.1`), and preserves `CREATE_NO_WINDOW`. `_check_adapter()` applies `is_virtual_interface()` filtering alongside `scanner.py`. `run_quick_troubleshoot()` probes adapter, `gateway_ip` (`count=4`), fixed external probes `1.1.1.1` → fallback `8.8.8.8` (`count=4`), and `socket.gethostbyname("google.com")`, classifying all 5 outcomes plus non-contradictory handling when Hop 3 succeeds while the router blocks direct ICMP pings.<br>**Live Check:** Live router/ISP disconnect capture `[PENDING LIVE CAPTURE]`. |
| **3. Analyzer & Scoring**<br>(`analyzer.py`, `web_api.py`) | **FIXED** / **PASS** | **Verified:** Single canonical `evaluate_scan_ground_truth()` drives Dashboard, Devices, Security, Reports UI, HTML, and PDF exports. `score_band()` and JS `scoreBand()` share the unified scale (`90+` Excellent, `75–89` Good, `50–74` Fair, `<50` Poor) with `apply_critical_factor_cap()`, self-only caps (`<= 45`), WAN-down/DNS-failed caps (`<= 55` + `"Not ready"` readiness), and `0` score + `None` (`"—"`) latencies when empty or all-unreachable. `_evaluate_radar_and_metrics()` computes real Stability latency spread (`max - avg`). `flag_new_devices()` treats an empty `known_macs` set as the initial baseline (`is_new=False`). `analyze_open_ports()` maps common ports plus generic fallback to plain-English explanations/fixes, and `resolve_device_name()` filters `_PLACEHOLDER_DEVICE_NAMES` down to `"Unnamed device"`. |
| **4. Persistence**<br>(`db_manager.py`) | **PASS** | **Verified:** `DatabaseManager.initialize()` creates `scans`, `devices`, `device_profiles`, and `expected_findings` tables and safely runs `PRAGMA table_info()` `ALTER TABLE` migrations (`wan_reachable`, `dns_resolved`, `fault_layer` on `scans`; `vendor_override` on `device_profiles`), while normalizing/migrating legacy hyphen/lowercase MACs. `save_scan()` preserves `None` latencies for unreachable scans. `update_scan_device_ports()` persists multi-device port sweeps atomically. `get_scan_by_id()` and `get_previous_scan_for()` power `get_scan_report(scan_id)`, `set_finding_expected()` persists suppressed advisories, and `clear_all_data()` atomically resets all tables. |
| **5. Reporting**<br>(`report_generator.py`, `report_template.html`) | **FIXED** / **PASS** | **Verified:** `generate_html_report()` renders `templates/report_template.html` using `Jinja2` with `autoescape=select_autoescape(["html", "xml"])`, base64-embeds `assets/logo.png` (or falls back to an inline `<svg>` brand mark), includes `@media print` pagination/color-adjust rules, and embeds zero external links or emojis. `generate_pdf_report()` builds an A4 Portrait `_BlipReportPDF` with `SegoeUI` TTF loading or Latin-1 fallback via `_pdf_text()` (NFKD + glyph mapping), `_pdf_ensure_space()` page-break guards, repeating device table headers (`draw_header()`), and a hairline page footer. `format_support_summary()` uses `resolve_device_name()` and preserves `"—"` for unreachable latencies. `default_report_filename()` produces `blip_report_YYYY-MM-DD_HH-MM-SS.{pdf,html}`. |
| **6. Bridge, Packaging & Safety**<br>(`web_api.py`, `web_window.py`, `main.py`, `paths.py`, `web/`, `app_window.py`) | **FIXED** / **PASS** | **Verified:** `blip/core/paths.py` provides PyInstaller-safe `get_resource_root()` and `get_data_root()` backed by `build_exe.ps1` (`--add-data "blip/data;blip/data"`). `BlipWebApi` uses `__slots__ = ("_controller_id",)` keeping `threading.Lock`, `sqlite3`, and worker threads isolated inside `_CONTROLLERS`. `_scan_worker()` automatically runs `scan_all_device_ports()` on active devices before canonical evaluation and DB persistence; `rescan_all_ports()` synchronizes Dashboard, Devices Inspector, Security, and Reports; `start_live_watch()` and `ping_single_device()` enforce private-IPv4 bounds with explicit error/timeout feedback; `styles.css`/`app.js` prevent stacked skeletons across all pages and default Reports to the newest scan. |

---

## 4. Requirements Traceability Matrix

### 4.1 Official Features 1–5 & Functional Requirements (FR-1 – FR-16)

| Requirement / Feature | Mapped Implementation | Verification Status |
|---|---|---|
| **Feature 1 — Local Discovery & Identity** (`FR-1`, `FR-2`) | `scanner.get_local_network_info()`, `validate_scan_network()`, `troubleshooter.get_default_gateway()`, `arp_lookup()`, `_local_mac_addresses()`, `oui_lookup.lookup_vendor_info()`, `analyzer.infer_device_type()`, `db_manager.set_device_nickname()`, `set_device_vendor()`, `resolve_device_name()` | **PASS** (22 scanner tests + 9 OUI tests + DB/API MAC persistence tests; live LAN capture `[PENDING LIVE CAPTURE]`) |
| **Feature 2 — Ping & Live Latency Monitoring** (`FR-3`, `FR-4`, `FR-15`, `FR-16`) | `scanner.ping_host()`, `ping_metrics()`, `discover_devices()` (`progress_cb`, `cancel_event`), `web_api.start_live_watch()` (`1s`/`2s` rolling `Min`/`Avg`/`Max`/`Loss`), `ping_single_device()`, `app.js` `ResizeObserver` SVG chart & alert banners | **PASS** (ping `<1ms` fallback, `None` unreachable latency, cancel, Live Watch & Ping Once unit tests pass; live UI capture `[PENDING LIVE CAPTURE]`) |
| **Feature 3 — Health Score, Readiness & 3-Hop Troubleshooter** (`FR-7`, `FR-8`, `FR-9`, `FR-13`, `FR-14`) | `analyzer.evaluate_scan_ground_truth()`, `classify_status()`, `calculate_network_health()`, `apply_critical_factor_cap()`, `troubleshooter.run_quick_troubleshoot()` + `probe_wan_connectivity()`, `copy.HELP_ITEMS`, `copy.TECHNICAL_HELP`, `web/` `#help-popover` & trend chart | **PASS** (unified `90+/75-89/50-74/<50` + critical-factor/self-only/WAN-down caps, zero empty/unreachable score, all 5 fault layers + Hop-2 ICMP-blocked guard tested) |
| **Feature 4 — Security Inspection & Port Advisories** (`FR-6`, `FR-12`) | `scanner.scan_ports()`, `scan_all_device_ports()`, `analyzer.analyze_open_ports()`, `flag_new_devices()`, `generate_action_plan()`, `web_api.rescan_all_ports()`, `scan_device_ports()`, `recheck_device_port()`, `mark_finding_expected()`, `db_manager.expected_findings` | **PASS** (private-IPv4 rejection, multi-device sweep skipping unreachable hosts, Security device filter + rescan/re-check/expected persistence tested) |
| **Feature 5 — Persistence & Action Reports** (`FR-5`, `FR-10`, `FR-11`) | `db_manager.DatabaseManager`, `report_generator.generate_html_report()`, `generate_pdf_report()`, `format_support_summary()`, `templates/report_template.html`, `web_api.get_scan_report()`, `export_html()`, `export_pdf()`, `copy_support_summary()` | **PASS** (migrations, non-Latin PDF, zero external HTTP/HTML assets, newest-scan default selection, support summary & filename tests pass) |

### 4.2 Bonus & Enhanced Capabilities

| Bonus Capability | Implementation | Status |
|---|---|---|
| **5-Axis Diagnostic Radar & Factor Breakdown** | `analyzer.compute_radar_axes()` / `compute_radar_details()`, `app.js` `renderRadar()` | **PASS** |
| **Scan-over-Scan Comparison & Score/Latency Trend** | `web_api._build_scan_comparison()`, `_scan_payload()` (`trend_points`), `db_manager.get_previous_scan_for()`, `app.js` `renderTrend()` | **PASS** |
| **Interactive Device Inspector Drawer** | `app.js` `openDeviceInspector()`, `web_api.get_device_history()`, nickname & vendor override edit, pre-populated `open_ports` + rescan, Live Watch handoff | **PASS** |
| **Acknowledged Security Findings & Live Re-Check** | `db_manager.expected_findings`, `web_api.mark_finding_expected()`, `recheck_device_port()`, `rescan_all_ports()` | **PASS** |
| **Clear Saved Results Reset** | `db_manager.clear_all_data()`, `web_api.clear_results()`, confirmation alert dialog in `app.js` | **PASS** |
| **Light/Dark Themes & Legacy `--tk` Fallback** | `styles.css` layered themes + `main.py --tk` (`blip/gui/app_window.py`) | **PASS** |
| **Frozen PyInstaller Resource/Data Path Split** | `blip/core/paths.py` (`get_resource_root`, `get_data_root`) + `build_exe.ps1` (`--add-data "blip/data;blip/data"`) | **PASS** (packaged runtime `[PENDING LIVE CAPTURE]`) |

### 4.3 Non-Functional Requirements (NFRs)

| NFR | Observed Implementation / Verification | Status |
|---|---|---|
| **`< 60s` `/24` Scan Performance** | Concurrent `ThreadPoolExecutor(max_workers=min(64, len(hosts)))` with `timeout=1.0` per host | **PASS** by architecture; wall-clock `/24` duration `[PENDING LIVE CAPTURE]` |
| **Non-Blocking UI & Safe Shutdown** | Daemon worker threads + `threading.Event` cancel/stop + guarded `emit_js()` + `on_closing` `api.shutdown()` | **PASS** (verified by `test_scan_can_be_cancelled...`, `test_live_watch...`, `test_window_closing...`) |
| **Non-Admin Windows 11 Execution** | `icmplib.ping(..., privileged=False)` + Windows `ping.exe` fallback with `CREATE_NO_WINDOW`; `route`/`ipconfig`/`arp` via `CREATE_NO_WINDOW` | **PASS** (unit-tested with mocks; live non-admin run `[PENDING LIVE CAPTURE]`) |
| **100% Offline Frontend & Reports** | Zero CDN/font/external URLs in `blip/gui/web/` and `templates/report_template.html` (`test_html_report_...` asserts `"http://" not in html and "https://" not in html`) | **PASS** |
| **Team Portability & Python 3.12–3.13 Compatibility** | `pathlib.Path` relative paths; zero C-extension/Npcap deps (`psutil`, `icmplib`, `jinja2`, `fpdf2`, `matplotlib`, `pywebview`); compiles & passes on Python `3.13.7` | **PASS** |

---

## 5. Automated Verification Results

Both verification commands executed against the final codebase on Windows (`win32`, Python `3.13.7`, `pytest 9.2.0`):

1. **Bytecode Compilation:** `python -m compileall -q main.py blip tests` — **Exit Code `0`** (all Python modules across `main.py`, `blip/`, and `tests/` compiled with zero syntax errors).
2. **Test Suite:** `python -m pytest -v` — **Exit Code `0` (`106 passed, 1 warning in 8.30s`)**, broken down as:
   - `tests/test_analyzer.py`: **13 passed**
   - `tests/test_database.py`: **7 passed**
   - `tests/test_oui_lookup.py`: **9 passed**
   - `tests/test_reporting.py`: **7 passed**
   - `tests/test_scanner.py`: **22 passed**
   - `tests/test_troubleshooter.py`: **17 passed**
   - `tests/test_web_api.py`: **31 passed**

*(The single pytest warning is an upstream third-party `anyio 4.13.0` deprecation notice regarding `pytest 10` `CallSpec2`, unrelated to BLIP.)*
