# Task Prompt 6: Build Responsive `pywebview` Desktop UI (3 Sub-Rounds)

Reference `#file:prompts/00_guardrails.md`, `#file:prompts/01_design_system.md`,
`#file:docs/system-design.md`, `#file:blip/gui/theme.py`, and `#file:blip/gui/copy.py`.

## Sub-Round UI-1: Python Bridge (`web_api.py`), Window (`web_window.py`) & `main.py`
Inspect `blip/core/scanner.py`, `blip/core/analyzer.py`, `blip/core/troubleshooter.py`,
`blip/database/db_manager.py`, `blip/reporting/report_generator.py`, `main.py`,
and `requirements.txt`.
1. Add `pywebview` to `requirements.txt`.
2. Create `blip/gui/web_api.py` exposing `BlipWebApi`:
   - `get_initial_state()` -> latest scan, history trend points, nicknames, copy/glossary.
   - `start_scan()`, `cancel_scan()` -> daemon thread running `discover_devices`
     with `progress_cb` and `cancel_event`, pushing `window.evaluate_js(...)` events.
   - `run_troubleshoot()` -> runs `run_quick_troubleshoot()` in daemon thread and
     pushes result via `evaluate_js`.
   - `rename_device(mac, nickname)` -> persists via `db_manager.set_device_nickname`.
   - `start_live_watch(target)`, `stop_live_watch()` -> 1.5s background loop pushing ticks.
   - `scan_device_ports(ip)` -> runs `scan_ports(ip)` in daemon thread.
   - `export_html()`, `export_pdf()` -> opens native save dialog (or saves cleanly)
     via `report_generator.py` and returns file path + status.
   - `copy_support_summary()` -> copies `format_support_summary(...)` to clipboard
     (using Windows `clip` / tkinter clipboard fallback cleanly) and returns text.
   - Include pure-Python helpers in `web_api.py` (or `analyzer.py` read-only wrapper)
     to compute the 5 Radar axes (`speed`, `stability`, `packet_loss`,
     `device_health`, `security`), rule-based plain-English `insights` list,
     and inferred `device_type` (`router`, `laptop`, `phone`, `tv`, `iot`, `unknown`).
3. Create `blip/gui/web_window.py` launching `webview.create_window(...)` pointing
   to `blip/gui/web/index.html` with `js_api=api`, minimum size `1100x700`,
   default `1280x800`, and clean `closing` hook stopping active scan/Live Watch threads.
4. Update `main.py` to launch `web_window.py` by default and legacy `app_window.py`
   when `--tk` is passed. Create a minimal placeholder `blip/gui/web/index.html`
   to verify launch if `index.html` doesn't exist yet.

## Sub-Round UI-2: App Shell, Responsive Layout, Themes & Core Markup (`index.html` + `styles.css`)
1. Build `blip/gui/web/index.html` and `blip/gui/web/styles.css` strictly offline:
   - Sidebar (`Dashboard`, `Devices`, `Ping Test`, `Reports`, `Security`) +
     Light/Dark theme switch + `"Local only"` footer.
   - Top Greeting Header (`"Here's your network review"`, `Last scan` chip,
     `Scan network` / `Cancel`, `Download Report`, `?` Help modal button) +
     live progress bar + dismissible high-latency/loss alert banner.
   - Responsive CSS Grid/Flexbox cards for all 5 pages, skeleton shimmer classes,
     horizontal latency range bar styles, clickable chevron action rows, and
     accessible Help modal.
   - Implement both `:root` (Light default) and `[data-theme="dark"]` (LabsAI navy)
     CSS custom properties from `prompts/01_design_system.md` §9.1.

## Sub-Round UI-3: Charts, SVG Icons, Animations & Bridge Wiring (`app.js`)
1. Build `blip/gui/web/app.js` connecting cleanly to `window.pywebview.api`:
   - Inline SVG Lucide-style icon helper (`router`, `laptop`, `phone`, `tv`, `iot`,
     `check-circle`, `alert-triangle`, `x-circle`, `chevron-right`, `sun`, `moon`,
     `shield`, `download`, `copy`, `help-circle`).
   - Animated SVG **Health Score Ring** + count-up number animation + 4 Activity
     Readiness tiles.
   - Pure inline SVG **5-Axis Radar Chart** with `%` vertex labels.
   - Pure inline SVG **Score Trend Area Chart** with gradient fill + comparison
     line (Previous Scan vs. Typical Home Network 80) + right-side score tiles.
   - **Insights Card** icon rows + **Clickable Recommended Actions** with chevrons
     routing straight to the relevant device/page/troubleshooter.
   - **Devices Table** with search/sort, inline Nickname rename modal/edit,
     device-type SVG icon, `NEW` badge, latency **Range Bars**, Avg/Max Latency,
     Packet Loss %, and Status pills.
   - **Ping Test Live Watch** SVG/Canvas rolling 30-sample chart + live Avg/Max/Loss tiles.
   - **3-Hop Troubleshooter** animated stepper + **Security** risk-ranked port cards
     + **Reports** preview/export/copy handlers + skeleton shimmer during active scans.