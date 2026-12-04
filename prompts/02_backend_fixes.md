# Step 2: Implement Ground-Truth Pipeline & All Audit Fixes

Follow `#file:prompts/00_backend_guardrails.md` and the verified audit findings
from `#file:prompts/01_backend_audit.md`. Inspect and update:
`blip/core/paths.py` (new), `main.py`, `blip/core/scanner.py`,
`blip/core/troubleshooter.py`, `blip/core/analyzer.py`,
`blip/database/db_manager.py`, `blip/reporting/report_generator.py`,
`blip/gui/web_window.py`, `blip/gui/web_api.py`, and `blip/gui/web/app.js`.

1. **Canonical Ground-Truth Evaluator (`blip/core/analyzer.py`):**
   - Create `evaluate_scan_ground_truth(...)` as the SINGLE scoring, radar,
     readiness, insight, and security-finding pipeline shared across Dashboard,
     Devices, Security, Reports UI, HTML, and PDF:
     - `summary`: `device_count`, `reachable_count`, `slow_count`, `unreachable_count`,
       `avg_latency_ms` (`None` if no reachable latencies), `max_latency_ms` (`None`
       if none), `packet_loss_pct`, `spread_ms`. Exclude `Unreachable` rows even
       if a stale latency number exists; handle `packet_loss: None` safely in
       `calculate_statistics()` without raising `TypeError`.
     - `wan_status`: `internet_reachable: bool | None`, `dns_resolved: bool | None`,
       `fault_layer: str | None`.
     - `radar_axes` + `radar_details`: compute ONCE here (removing duplicate
       `_factor_scores_for_cap` / `_evaluate_radar` / `_radar_axes_for_report`
       implementations) using the unified scale (`90+` Excellent, `75–89` Good,
       `50–74` Fair, `<50` Poor).
     - `health`: unified `score` (`0–100`), `label`, critical-factor (`<50%`) Fair
       cap, `verdict`, and `activity_readiness`.
     - `security_findings` + `priority_actions` + `insights`:
       - Deduplicate open-port findings (do NOT emit both a `port:` row and a
         duplicate `rec:` row for the same port).
       - Use **stable, nickname-independent finding keys** (`port:<mac_or_ip>:<port>`,
         `weak:<mac_or_ip>`, `unreachable:<mac_or_ip>`, `new:<mac>`) so renaming
         a device never breaks saved `expected_findings` keys.
       - Apply `expected_findings` directly inside `evaluate_scan_ground_truth()`
         so acknowledged findings stop penalizing `Security` score and `Priority actions`.
   - Enforce ALL edge-case invariants:
     - Empty (`[]`) or `0` reachable -> `score = 0`, `"Poor"`, `None` latencies
       (`"—"`), all activities `"Not ready"`.
     - Self-only (`This PC` only, router unreachable) -> cap score (`<= 45`),
       warn `"No router or peer devices responded"`.
     - LAN OK + WAN/DNS unreachable -> cap score (`<= 55 Fair` or `Poor`), mark
       internet activities (`Video calls`, `Online gaming`, `HD streaming`,
       `Web browsing`) as `"Not ready"` (`"No internet connection (LAN only)"`),
       surface clear verdict/insight (`"Your router responded, but no internet
       connection was detected."`).
     - NEVER coerce `None` latency to `0` anywhere.

2. **Database Schema, Unique `scan_id` & State Persistence (`db_manager.py`):**
   - Fix `save_scan()` 1-second `scan_id` collision by adding sub-second/UUID
     uniqueness (e.g., `%Y%m%d%H%M%S_%f` or `uuid4().hex[:6]`).
   - Safely migrate `scans` via `PRAGMA table_info(...)` to store
     `wan_reachable INTEGER`, `dns_resolved INTEGER`, and `fault_layer TEXT`.
   - Persist scanned `open_ports` back onto the scan's `devices` rows in SQLite
     when `scan_device_ports()` or `recheck_device_port()` runs so historical/reloaded
     scans retain port findings and `Security` scores.

3. **Scanner & Troubleshooter Hardening (`scanner.py`, `troubleshooter.py`):**
   - In `troubleshooter._check_adapter()`: apply the exact same VPN/virtual
     adapter exclusion filter from `scanner.get_local_network_info()` so active
     VPN/WSL adapters don't mask a disconnected Wi-Fi/Ethernet interface.
   - Pass `encoding="utf-8", errors="replace"` to all `subprocess.run(..., text=True)`
     calls in `scanner.py` and `troubleshooter.py`.
   - In `scanner.py`: fix Windows `ping.exe` regex for `time<1ms` / `<1ms`
     (parse as `<= 1.0 ms`, not `None`), enforce `not is_unspecified and not is_multicast`
     in `_private_ipv4_address()`, and filter `isup=True` in `_local_mac_addresses()`.

4. **Bridge Synchronization, Thread Safety & `paths.py` (`web_api.py`, `web_window.py`, `paths.py`, `main.py`):**
   - Create `blip/core/paths.py` with `get_resource_root()` (`sys._MEIPASS` when
     frozen else repo root) and `get_data_root()` (executable parent when frozen
     else repo root), and wire `main.py`, `web_window.py`, and `report_generator.py`.
   - During `start_scan()`, run a fast WAN/DNS check (`<= 2s` timeout) via
     `troubleshooter.py` and pass `wan_status` into `evaluate_scan_ground_truth()`.
   - Whenever `run_quick_troubleshoot()`, `scan_device_ports()`,
     `recheck_device_port()`, `mark_finding_expected()`, or `rename_device()`
     completes, persist updates and re-run `evaluate_scan_ground_truth()` returning
     unified `radar_axes`, `radar_details`, `health`, `summary`, `action_plan`,
     `insights`, `security_findings`, `history`, and `scan_comparison`.
   - Guard `_network_info` under `self._lock`, track `_port_scan_thread` +
     `_troubleshoot_thread` cleanly (joining them in `shutdown()`), and add a
     generation/epoch guard in `clear_results()` + join in-flight workers so
     canceled/dying threads can never write stale data after a reset.

5. **Reporting & Frontend Thin-Client Alignment (`report_generator.py`, `app.js`):**
   - Fix `_tone_for_status("good")` in `report_generator.py` from `"warn"` -> `"ok"`.
   - Have `report_generator.py` consume the canonical ground-truth fields (`radar_axes`,
     `health`, `summary`, `None` -> `"—"` instead of `"0 ms"`).
   - Remove/minimize duplicated math in `blip/gui/web/app.js` (`scanMaxLatency`,
     `scanLatencyAverage`, `scoreBand`, `buildVerdictSentence`, duplicate
     `PORT_DETAILS`/`buildSecurityFindings`) so all 5 pages (`Dashboard`, `Devices`,
     `Live Watch`, `Reports` including historical previews, `Security`) consume
     canonical backend fields and stay 100% in sync on rename, port scan,
     expected-finding toggle, and troubleshoot updates.