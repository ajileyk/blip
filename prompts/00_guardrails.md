# BLIP Copilot Guardrails

You are modifying **BLIP**, a portable Windows 11 (Python 3.12–3.13) desktop
network monitoring application. Follow every rule below strictly:

## 1. Exact Repo-Relative File Boundaries (Do NOT Duplicate Files)
- Entry point: `main.py`
- Core networking & analysis: `blip/core/scanner.py`, `blip/core/analyzer.py`,
  `blip/core/oui_lookup.py`, `blip/core/troubleshooter.py`
- Persistence: `blip/database/db_manager.py` (DB file: `blip_history.db`)
- GUI (Primary `pywebview` + Legacy Tkinter fallback):
  - Shared tokens & copy (NO `tkinter` imports): `blip/gui/theme.py`, `blip/gui/copy.py`
  - Primary Web UI: `blip/gui/web_api.py`, `blip/gui/web_window.py`,
    `blip/gui/web/index.html`, `blip/gui/web/styles.css`, `blip/gui/web/app.js`
  - Legacy fallback (keep intact): `blip/gui/app_window.py`, `blip/gui/styles.py`
- Reporting: `blip/reporting/report_generator.py` + `templates/report_template.html`
- Tests: `tests/test_scanner.py`, `tests/test_analyzer.py`, `tests/test_database.py`,
  `tests/test_troubleshooter.py`, `tests/test_reporting.py`
- NEVER create alternate copies of existing files (e.g., no `scanner_v2.py` or
  `index_new.html`).

## 2. Portability Across Team Machines
- Resolve all paths (database, templates, web assets, exported reports) using
  `pathlib.Path` relative to the repository/project root—NEVER hardcode
  absolute paths, drive letters, or user home directory names.
- Detect active interfaces dynamically via `psutil` and `socket` (preferring
  real private LAN/Wi-Fi adapters over VPN/virtual adapters).

## 3. Three-Tier & Safety Rules
- Preserve strict separation: `blip/gui/` (UI & bridge only), `blip/core/`
  (networking & analysis), `blip/database/` (SQLite only), `blip/reporting/`
  (HTML/PDF/text).
- Do NOT modify `blip/core/`, `blip/database/`, or `blip/reporting/` logic
  when building the `pywebview` UI unless fixing a verified bug.
- NEVER put network I/O, `subprocess`, or raw SQL inside `blip/gui/`.
- NEVER relax `validate_scan_network()` or `scan_ports()` in `blip/core/scanner.py`—
  subnet and port scanning must reject any non-private IPv4 target.
- The ONLY allowed outbound check outside the local subnet is
  `run_quick_troubleshoot()` in `blip/core/troubleshooter.py` (`1.1.1.1`/`8.8.8.8` + `google.com`).

## 4. Windows 11 & Python 3.12–3.13 Compatibility
- Do NOT introduce `netifaces`, `scapy`, or packages requiring C compilation or Npcap.
- Preserve `icmplib` -> Windows `ping.exe` fallback on permission errors.
- Always suppress console popups on Windows `subprocess.run` using
  `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`.

## 5. pywebview Offline & Bridge Rules
- **100% Offline Frontend:** NEVER reference external CDNs (`https://...`),
  external icon libraries, or Google Fonts in `blip/gui/web/`. Use inline SVG
  Lucide-style icons and pure inline SVG/Canvas/JS charts.
- Every `web_api.py` method exposed to JS must accept/return JSON-serializable
  Python primitives (`dict`, `list`, `str`, `int`, `float`, `bool`, `None`).
- Background scan and Live Watch threads must push updates via guarded
  `window.evaluate_js(...)` calls and stop cleanly when the window closes.
- Keep `blip/gui/theme.py` and `blip/gui/copy.py` free of `tkinter` and
  `webview` imports so reporting and unit tests stay headless-safe.

## 6. Threading, DB Migration & Metric Integrity
- `blip_history.db` may already exist on disk; preserve `PRAGMA table_info(...)`
  safe migrations.
- Keep **both** `avg_latency` and `max_latency` intact across scanner, DB, UI,
  and reports.

## 7. pywebview Presentation Layer Rules (`feat/ui-pywebview`)
- Do NOT rewrite or alter `blip/core/`, `blip/database/`, or `blip/reporting/`
  business logic for UI convenience; wire the UI through `blip/gui/web_api.py`.
- Keep `blip/gui/app_window.py` intact as a fallback; new UI files live in
  `blip/gui/web_api.py`, `blip/gui/web_window.py`, and `blip/gui/web/`.
- **100% Offline Frontend:** NEVER use `<script src="https://...">`, CDN CSS,
  or Google Fonts links. Bundle all icons as inline SVG (Lucide-style paths)
  and render charts with pure inline SVG/Canvas or local static JS files.
- **Bridge Safety:** Every method on the `pywebview` JS API class must return
  JSON-serializable Python primitives (`dict`, `list`, `str`, `int`, `float`, `bool`, `None`).
- **Thread Safety:** Background scan/Live Watch threads push updates via
  `window.evaluate_js(...)` safely (guarding against closed windows).