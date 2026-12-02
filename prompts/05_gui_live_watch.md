# Task Prompt 4: GUI Usability, 3-Hop Troubleshooter, Nicknames & Live Watch

Inspect these exact files before editing:
- `main.py`
- `blip/gui/app_window.py`
- `blip/core/scanner.py`
- `blip/core/troubleshooter.py`
- `blip/core/analyzer.py`
- `blip/database/db_manager.py`
- `blip/reporting/report_generator.py`

Follow `prompts/00_guardrails.md` and `prompts/01_design_system.md`. All network work
MUST run in background daemon threads and update UI solely via `root.after(0, ...)`.

Import color/spacing constants from blip/gui/theme.py, copy from blip/gui/copy.py, and ttk/Card/pill helpers from blip/gui/styles.py. Use the row-frame table pattern from prompts/01_design_system.md (§4.8) for the Devices page so status pills, NEW badges, and role tags render cleanly.

Update `blip/gui/app_window.py`:

1. **Global Scan Bar, Progress, Alert Banner & Help Modal:**
   - Wire scan button to pass `progress_cb` and a `threading.Event` `cancel_event`
     to `discover_devices()`; show live progress (`"Scanning X / N hosts..."`)
     and an active **Cancel** button during scans.
   - Show a dismissible threshold alert banner when any device exceeds
     configurable latency/loss thresholds (default: `80 ms` avg latency or `5%` loss).
   - Add a **"?" Metric Help** button opening a clean `Toplevel` modal explaining
     Latency, Max Latency, Packet Loss, MAC Address, and Open Ports in plain English.
   - Display friendly recovery messages on disconnected-network or permission errors.

2. **Dashboard Page:**
   - Add **Network Health Score (0–100)** KPI card + 4 **Activity Readiness** badges
     (`Video Calls`, `Online Gaming`, `HD Streaming`, `Web Browsing`) + trend line.
   - Add **"Quick Health Check (Wi-Fi vs. Router vs. ISP)"** button triggering
     `run_quick_troubleshoot()` in a background thread and rendering the plain-English
     fault diagnosis card and recommended actions.

3. **Devices Page:**
   - Display Nickname, Hostname, Vendor / Role, IP, MAC, **Avg Latency**,
     **Max Latency**, **Packet Loss %**, Status badge, and `NEW` indicator.
   - Add **"Rename Device"** (and double-click) dialog saving custom nicknames via
     `db_manager.set_device_nickname(mac, nickname)` and refreshing the row immediately.

4. **Ping Test Page — Real-Time "Live Watch":**
   - Add **"Start Live Watch" / "Stop Live Watch"** toggle for a selected device or gateway.
   - Poll every ~1.5 seconds in a daemon thread (stopped cleanly via `threading.Event`
     on Stop or window close) and update a scrolling Matplotlib chart (last 30 samples)
     plus live Avg Latency, Max Latency, and Packet Loss counters.

5. **Reports & Security Pages:**
   - Reports page: Add **Export HTML**, **Export PDF**, and **Copy Summary for Tech Support**
     buttons (using `self.clipboard_clear()` / `self.clipboard_append()` + status toast).
   - Security page: Highlight **"New Devices Detected"** card + risk-ranked port
     and connectivity cards showing **Risk Badge + Plain Meaning + Fix Step**.