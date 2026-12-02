# BLIP Copilot Guardrails

You are modifying **BLIP**, a portable Windows 11 (Python 3.12–3.13) desktop
network monitoring application. Follow every rule below strictly:

## 1. Exact Repo-Relative File Boundaries (Do NOT Duplicate Files)
- Entry point: `main.py`
- Core networking & analysis: `blip/core/scanner.py`, `blip/core/analyzer.py`
  (New modules allowed only: `blip/core/oui_lookup.py`, `blip/core/troubleshooter.py`)
- Persistence: `blip/database/db_manager.py` (DB file: `blip_history.db`)
- GUI: blip/gui/app_window.py (New UI helper modules allowed: blip/gui/theme.py, blip/gui/copy.py, blip/gui/styles.py)
- Reporting: `blip/reporting/report_generator.py` + `templates/report_template.html`
- Tests: `tests/test_scanner.py`, `tests/test_analyzer.py`, `tests/test_database.py`
  (New test files allowed: `tests/test_troubleshooter.py`, `tests/test_reporting.py`)
- NEVER create alternate copies of existing files (e.g., no `scanner_v2.py` or
  `new_report.html`). Check `blip/*/__init__.py` before adding imports.

## 2. Portability Across Team Machines
- Resolve all paths (database, templates, exported reports, assets) using
  `pathlib.Path` relative to the repository/project root—NEVER hardcode
  absolute paths, drive letters, or user home directory names.
- Make zero assumptions about hardware vendor, Wi-Fi adapter naming, or Windows
  username; detect the active interface dynamically via `psutil` and `socket`.

## 3. Three-Tier & Safety Rules
- Preserve strict separation: `blip/gui/` (UI only), `blip/core/` (networking
  & analysis), `blip/database/` (SQLite only), `blip/reporting/` (HTML/PDF/text).
- NEVER put network I/O, `subprocess`, or raw SQL inside `blip/gui/app_window.py`.
- NEVER relax `validate_scan_network()` or `scan_ports()` in `blip/core/scanner.py`—
  subnet and port scanning must reject any non-private IPv4 target.
- The ONLY allowed outbound check outside the local subnet is
  `run_quick_troubleshoot()` in `blip/core/troubleshooter.py`, using a fixed
  connectivity probe (`1.1.1.1` / `8.8.8.8`) and single DNS lookup (`google.com`).

## 4. Windows 11 & Python 3.11+ Compatibility
- Do NOT introduce `netifaces`, `scapy`, or packages requiring C compilation or Npcap.
- Use `psutil`, `socket`, `ipaddress`, `icmplib`, and Windows `subprocess`
  (`ping.exe`, `arp -a`, `ipconfig` / `route print`).
- Preserve the `icmplib` -> Windows `ping.exe` fallback on permission errors.
- Always suppress console popups on Windows `subprocess.run` using
  `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`.

## 5. Threading & Existing SQLite Migration Safety
- Run all scans, 3-hop checks, Live Watch loops, and port scans in daemon threads.
- NEVER mutate Tkinter widgets or Matplotlib canvases from worker threads;
  marshal updates via `root.after(0, ...)`.
- `blip_history.db` may already exist on disk. All SQLite changes in
  `blip/database/db_manager.py` MUST use `CREATE TABLE IF NOT EXISTS` and
  `PRAGMA table_info(...)` checks before `ALTER TABLE ... ADD COLUMN` so existing
  databases upgrade cleanly without data loss or `OperationalError`.

## 6. Code & Metric Integrity
- Add type hints, docstrings, and concise networking comments.
- Preserve existing public function signatures unless adding optional default
  arguments (`progress_cb=None`, `cancel_event=None`).
- Keep **both** `avg_latency` and `max_latency` intact across scanner, DB, GUI, and reports.