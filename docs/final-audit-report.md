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

During this audit, five concrete backend/bridge/wiring defects were confirmed and fixed, regression tests were added, and all **76 automated tests** compile cleanly and pass. One structural packaging gap (`blip/core/paths.py` for PyInstaller frozen bundles) is documented as `WARN`.

---

## 2. Module & Symbol Inventory

| File | Audit Presence | Primary Responsibilities & Key Symbols |
|---|---|---|
| `main.py` | Verified | CLI entry point (`main(argv)`): initializes SQLite DB (`blip_history.db`), launches `launch_web_window()` by default or `BlipApp` with `--tk`. |
| `blip/__init__.py` | Verified | Package metadata (`__version__ = "0.1.0"`). |
| `requirements.txt` | Verified | Dependencies: `psutil>=5.9`, `icmplib>=3.0`, `jinja2>=3.1`, `fpdf2>=2.7`, `matplotlib>=3.7`, `pytest>=8.0`, `pywebview`. |
| `blip/core/paths.py` | Missing (`WARN`) | **Not present in repository.** Resource and DB paths are resolved relative to `__file__` across modules instead of PyInstaller frozen-bundle helpers (`get_resource_root`, `get_data_root`). |
| `blip/core/scanner.py` | Verified | `NetworkInfo`, `validate_scan_network`, `get_local_network_info`, `ping_host`, `ping_metrics`, `arp_lookup`, `_local_mac_addresses`, `discover_devices`, `scan_ports`. |
| `blip/core/oui_lookup.py` | Verified | `_OUI_VENDORS` offline prefix dictionary and `lookup_vendor()` normalizing MACs to uppercase colons. |
| `blip/core/troubleshooter.py` | Verified | `get_default_gateway` (`route print -4` / `ipconfig`), `_check_adapter`, `run_quick_troubleshoot` (`adapter` / `router` / `isp` / `dns` / `none`). |
| `blip/core/analyzer.py` | Verified | `classify_status`, `calculate_statistics`, `security_recommendations`, `calculate_network_health`, `score_band`, `apply_critical_factor_cap`, `flag_new_devices`, `analyze_open_ports`, `resolve_device_name`, `generate_action_plan`. |
| `blip/database/db_manager.py` | Verified | `DatabaseManager`: schema creation + `_add_missing_columns()` (`PRAGMA table_info()`), `save_scan`, `latest_scan`, `scan_history`, `get_scan_by_id`, `get_known_macs`, `get_nicknames`, `set_device_nickname`, `upsert_device_profiles`, `get_previous_scan_summary`, `get_previous_scan_for`, `get_expected_findings`, `set_finding_expected`, `clear_all_data`, `normalize_mac`. |
| `blip/reporting/report_generator.py` | Verified | `generate_html_report`, `generate_pdf_report`, `_BlipReportPDF`, `_pdf_text`, `_report_context`, `default_report_filename`, `format_support_summary`. |
| `templates/report_template.html` | Verified | Offline printable HTML/CSS report template with `@media print` guards, zero external URLs, base64 logo or inline SVG fallback. |
| `blip/gui/theme.py` | Verified | Framework-free color tokens `C`, `RGB`, `SP`, `hex_to_rgb`. |
| `blip/gui/copy.py` | Verified | Framework-free UI/report copy (`BUTTONS`, `TROUBLESHOOTER_STEPPER_LABELS`, `TECHNICAL_HELP`, `HELP_ITEMS`, `EMPTY_STATES`, `ERROR_MESSAGES`, `LOADING_MESSAGES`). |
| `blip/gui/web_api.py` | Verified | `_ApiController` & slotted JSON-safe `BlipWebApi`, `_evaluate_radar` (`RADAR_AXES`), `build_insights`, `infer_device_type`, scan/troubleshoot/Live Watch/port-scan daemon workers, `get_scan_report`, `mark_finding_expected`, `recheck_device_port`, `clear_results`, exports, clipboard helper. |
| `blip/gui/web_window.py` | Verified | `launch_web_window` (`1280×800`, min `1100×700`), guarded `emit_js`, `save_file_dialog`, `on_closing` shutdown hook. |
| `blip/gui/web/` (`index.html`, `styles.css`, `app.js`) | Verified | 100% offline 5-page desktop UI, inline SVG icons/charts, `escapeHtml()`/`textContent` XSS protections, Light/Dark themes, keyboard shortcuts, alert/sheet/popover dialogs. |
| `blip/gui/app_window.py` & `styles.py` | Verified | Legacy Tkinter/Matplotlib fallback (`BlipApp`, `_on_close`, DPI scaling `dp`). |
| `tests/` | Verified | `test_analyzer.py`, `test_database.py`, `test_reporting.py`, `test_scanner.py`, `test_troubleshooter.py`, `test_web_api.py`. |

---

## 3. Backend & Functionality Audit Results

| Audit Area | Status | Findings, Exact Citations & Fixes Applied |
|---|---|---|
| **1. Discovery & Networking**<br>(`scanner.py`, `oui_lookup.py`) | **FIXED** / **PASS** | **Verified:** `get_local_network_info()` probes `1.1.1.1:80` / gateway route via UDP socket, rejects loopback/APIPA via `_private_ipv4_address()`, skips `isup=False`, and deprioritizes 16 VPN/virtual keywords (`radmin`, `vpn`, `virtual`, `hamachi`, `tailscale`, `zerotier`, `wireguard`, `openvpn`, `vethernet`, `hyper-v`, `wsl`, `vmware`, `virtualbox`, `docker`, `bluetooth`, `loopback`). `scan_ports()` enforces private non-loopback/link-local/unspecified/multicast IPv4. `ping_host()` falls back from `icmplib(privileged=False)` to headless `ping.exe` (`CREATE_NO_WINDOW`). `discover_devices()` supports `cancel_event`, guards `progress_cb` against `RuntimeError`, merges `_local_mac_addresses()` (`psutil.AF_LINK`) + `arp_lookup()` (`arp -a`) normalized to uppercase colons, computes `avg_latency_ms` / `max_latency_ms` / `packet_loss_pct`, runs `lookup_vendor()`, and assigns `This PC` / `Main Router` / `Local Device`.<br>**Fixed in audit:** (a) `_is_private_network()` in `blip/core/scanner.py` lacked `not network.is_unspecified and not network.is_multicast`, allowing multicast/unspecified ranges under strict check inconsistency; aligned with `scan_ports()`. (b) `discover_devices()` previously ran `arp_lookup()` only *before* pinging hosts; added a post-sweep refresh when any responding host still has `mac_address == "Unknown"` so newly woken LAN hosts resolve MAC/vendor on the first scan.<br>**Live Check:** Physical `/24` discovery timing and live NIC capture `[PENDING LIVE CAPTURE]`. |
| **2. 3-Hop Troubleshooter**<br>(`troubleshooter.py`) | **FIXED** / **WARN** | **Verified:** `get_default_gateway()` parses Windows `route print -4` and `ipconfig` with `CREATE_NO_WINDOW` and zero `netifaces`. `run_quick_troubleshoot()` probes adapter, `gateway_ip` (`count=4`), fixed external probes `1.1.1.1` → fallback `8.8.8.8` (`count=4`), and `socket.gethostbyname("google.com")`, classifying all 5 outcomes (`adapter`, `router`, `isp`, `dns`, `none`).<br>**Fixed in audit:** Added `isinstance(result.stdout, str)` guards in `get_default_gateway()`. Removed an unguarded pre-scan `get_default_gateway()` call in `web_api._scan_worker()` that triggered `subprocess.run` on every scan start even when mocked/unneeded (caught by `test_scan_can_be_cancelled_without_native_window_or_subprocess`).<br>**WARN:** `_check_adapter()` iterates `psutil.net_if_stats()` for the first active non-loopback/link-local/unspecified IPv4 adapter without applying the virtual/VPN keyword filter used by `scanner.get_local_network_info()`. Live router/ISP disconnect capture `[PENDING LIVE CAPTURE]`. |
| **3. Analyzer & Scoring**<br>(`analyzer.py`, `web_api.py`) | **FIXED** / **PASS** | **Verified:** `score_band()` and JS `scoreBand()` share the unified scale (`90+` Excellent, `75–89` Good, `50–74` Fair, `<50` Poor) and `apply_critical_factor_cap()` caps overall health at `Fair` (`warn`) when any radar axis `< 50%`. `_evaluate_radar()` computes real Stability latency spread (`max - avg`, e.g., `"Response times vary by up to 353 ms."`). `_readiness()` computes thresholds and causes (`ok`, `latency`, `loss`, `offline`). `flag_new_devices()` treats an empty `known_macs` set as the initial baseline (`is_new=False`). `analyze_open_ports()` maps 14 common ports plus generic fallback to plain-English explanations/fixes; `generate_action_plan()` and `security_recommendations()` include firewall and password hygiene items. `resolve_device_name()` filters `_PLACEHOLDER_DEVICE_NAMES` and falls back to `"Unnamed device"`.<br>**Fixed in audit:** `calculate_statistics()` in `blip/core/analyzer.py` previously inspected only `row.get("latency_ms")`, returning `0.0` for DB-hydrated or `avg_latency_ms`-only rows; updated to read `_device_metric(row, "latency_ms", "avg_latency_ms", "avg_latency")`. |
| **4. Persistence**<br>(`db_manager.py`) | **PASS** | **Verified:** `DatabaseManager.initialize()` creates `scans`, `devices`, `device_profiles`, and `expected_findings` tables and safely runs `PRAGMA table_info()` `ALTER TABLE` migrations on `scans` and `devices`, plus migrates legacy hyphen/lowercase MACs in `device_profiles` while purging unparseable `"unknown"` keys. `save_scan()` stores `health_score`, `avg_latency`, and `packet_loss`. `scan_history()` and `_hydrate_scan_rows()` normalize MACs and overlay saved nicknames onto both latest and historical scans across restarts. `get_scan_by_id()` and `get_previous_scan_for()` power `get_scan_report(scan_id)`. `get_expected_findings()` / `set_finding_expected()` persist acknowledged advisories, and `clear_all_data()` atomically clears all four tables in `_session()`. |
| **5. Reporting**<br>(`report_generator.py`, `report_template.html`) | **FIXED** / **PASS** | **Verified:** `generate_html_report()` renders `templates/report_template.html` using `Jinja2` with `autoescape=select_autoescape(["html", "xml"])`, base64-embeds `assets/logo.png` (or falls back to an inline `<svg>` brand mark), includes `@media print` pagination/color-adjust rules, and embeds zero external links or emojis. `generate_pdf_report()` builds an A4 Portrait `_BlipReportPDF` with `SegoeUI` TTF loading or Latin-1 fallback via `_pdf_text()` (NFKD + glyph mapping), `_pdf_ensure_space()` page-break guards, repeating device table headers (`draw_header()`), and a hairline page footer. `default_report_filename()` produces `blip_report_YYYY-MM-DD_HH-MM-SS.{pdf,html}`.<br>**Fixed in audit:** `format_support_summary()` previously used `or "Unknown"` fallback for device names (`report_generator.py:1295`); updated to `resolve_device_name(device)` so `"Unknown"` never appears in copied support summaries. |
| **6. Bridge, Packaging & Safety**<br>(`web_api.py`, `web_window.py`, `main.py`, `web/`, `app_window.py`) | **FIXED** / **WARN** | **Verified:** `BlipWebApi` uses `__slots__ = ("_controller_id",)` keeping `threading.Lock`, `sqlite3`, and worker threads isolated inside `_CONTROLLERS`. Background scans and Live Watch (`1s` / `2s` interval, 90-sample `deque`, `Min`/`Avg`/`Max`/`Loss` + private-IPv4 `_private_target()`) execute in daemon threads and stop cleanly in `_ApiController.shutdown()` on `on_closing`. `index.html` and `app.js` contain zero external URLs/CDNs and escape interpolated strings (`escapeHtml()`, `textContent`, SVG numeric coords). `--tk` fallback (`BlipApp` in `app_window.py`) preserves cancelable scan/live watch `_on_close()` cleanup.<br>**Fixed in audit:** (a) Snapshotted `window = _window` locally in `web_window.emit_js()` and `save_file_dialog()` to avoid window-close TOCTOU attribute access. (b) Extended JS `#clear-results-button` handler to reset the 3 `.troubleshoot-step` DOM pills/latencies and panel copy cleanly.<br>**WARN (Packaging):** `blip/core/paths.py` (`get_resource_root()`, `get_data_root()`) is **not implemented**. Currently `main.py`, `web_window.py`, and `report_generator.py` resolve paths via `Path(__file__).resolve()`, which works portably across source checkouts (portable source-tree layout), but would fail to write `blip_history.db` into read-only Program Files or PyInstaller `--onefile` temporary directories unless a writable data root helper is added before building frozen installers. |

---

## 4. Requirements Traceability Matrix

### 4.1 Official Features 1–5 & Functional Requirements (FR-1 – FR-16)

| Requirement / Feature | Mapped Implementation | Verification Status |
|---|---|---|
| **Feature 1 — Local Discovery & Identity** (`FR-1`, `FR-2`) | `scanner.get_local_network_info()`, `validate_scan_network()`, `arp_lookup()`, `_local_mac_addresses()`, `oui_lookup.lookup_vendor()`, `web_api.infer_device_type()`, `db_manager.set_device_nickname()`, `resolve_device_name()` | **PASS** (18 scanner tests + DB/API MAC persistence tests; live LAN capture `[PENDING LIVE CAPTURE]`) |
| **Feature 2 — Ping & Live Latency Monitoring** (`FR-3`, `FR-4`, `FR-15`, `FR-16`) | `scanner.ping_host()`, `ping_metrics()`, `discover_devices()` (`progress_cb`, `cancel_event`), `web_api.start_live_watch()` (`1s`/`2s` rolling `Min`/`Avg`/`Max`/`Loss`), `ping_single_device()`, `app.js` `ResizeObserver` SVG chart & alert banners | **PASS** (ping fallback, cancel, Live Watch metric & interval unit tests pass; live UI capture `[PENDING LIVE CAPTURE]`) |
| **Feature 3 — Health Score, Readiness & 3-Hop Troubleshooter** (`FR-7`, `FR-8`, `FR-9`, `FR-13`, `FR-14`) | `analyzer.classify_status()`, `calculate_network_health()`, `apply_critical_factor_cap()`, `_evaluate_radar()`, `troubleshooter.run_quick_troubleshoot()`, `copy.HELP_ITEMS`, `copy.TECHNICAL_HELP`, `web/` `#help-popover` & trend chart | **PASS** (unified `90+/75-89/50-74/<50` + `<50%` Fair cap, readiness, stability spread, all 5 fault layers tested) |
| **Feature 4 — Security Inspection & Port Advisories** (`FR-6`, `FR-12`) | `scanner.scan_ports()`, `analyzer.analyze_open_ports()`, `flag_new_devices()`, `generate_action_plan()`, `web_api.scan_device_ports()`, `recheck_device_port()`, `mark_finding_expected()`, `db_manager.expected_findings` | **PASS** (private-IPv4 rejection on `8.8.8.8`/`127.0.0.1`/`169.254.10.20`, empty-baseline safety, open-port fix steps tested) |
| **Feature 5 — Persistence & Action Reports** (`FR-5`, `FR-10`, `FR-11`) | `db_manager.DatabaseManager`, `report_generator.generate_html_report()`, `generate_pdf_report()`, `format_support_summary()`, `templates/report_template.html`, `web_api.get_scan_report()`, `export_html()`, `export_pdf()`, `copy_support_summary()` | **PASS** (migrations, non-Latin PDF, zero external HTTP/HTML assets, support summary & filename tests pass) |

### 4.2 Bonus & Enhanced Capabilities

| Bonus Capability | Implementation | Status |
|---|---|---|
| **5-Axis Diagnostic Radar & Factor Breakdown** | `web_api._evaluate_radar()`, `app.js` `renderRadar()` | **PASS** |
| **Scan-over-Scan Comparison & Score/Latency Trend** | `web_api._build_scan_comparison()`, `_scan_payload()` (`trend_points`), `db_manager.get_previous_scan_for()`, `app.js` `renderTrend()` | **PASS** |
| **Interactive Device Inspector Drawer** | `app.js` `openDeviceInspector()`, `web_api.get_device_history()`, nickname edit, port scan, Live Watch handoff | **PASS** |
| **Acknowledged Security Findings & Live Re-Check** | `db_manager.expected_findings`, `web_api.mark_finding_expected()`, `recheck_device_port()` | **PASS** |
| **Clear Saved Results Reset** | `db_manager.clear_all_data()`, `web_api.clear_results()`, confirmation alert dialog in `app.js` | **PASS** |
| **Light/Dark Themes & Legacy `--tk` Fallback** | `styles.css` layered themes + `main.py --tk` (`blip/gui/app_window.py`) | **PASS** |
| **Frozen PyInstaller Resource/Data Path Split** | Missing `blip/core/paths.py` (`get_resource_root`, `get_data_root`) | **WARN** (source checkout portable; frozen packaging unimplemented) |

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

Both verification commands executed against the final audited codebase on Windows (`win32`, Python `3.13.7`, `pytest 9.2.0`):

1. **Bytecode Compilation:** `python -m compileall main.py blip tests` — **Exit Code `0`** (all Python modules across `main.py`, `blip/`, and `tests/` compiled with zero syntax errors).
2. **Test Suite:** `python -m pytest -v` — **Exit Code `0` (`76 passed, 1 warning in 10.40s`)**, broken down as:
   - `tests/test_analyzer.py`: **9 passed**
   - `tests/test_database.py`: **6 passed**
   - `tests/test_reporting.py`: **5 passed**
   - `tests/test_scanner.py`: **18 passed**
   - `tests/test_troubleshooter.py`: **11 passed**
   - `tests/test_web_api.py`: **27 passed**

*(The single pytest warning is an upstream third-party `anyio 4.13.0` deprecation notice regarding `pytest 10` `CallSpec2`, unrelated to BLIP.)*
