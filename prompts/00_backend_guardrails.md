# BLIP Backend Ground-Truth & Edge-Case Guardrails

You are auditing and fixing **BLIP** on branch `fix/backend-ground-truth`
(Windows 11, Python 3.12–3.13). Follow these strict invariants:

## 1. Single Ground-Truth Principle
- Every page (`Dashboard`, `Devices`, `Live Watch`, `Reports`, `Security`,
  `Status Bar`) AND exported HTML/PDF reports MUST derive numbers, scores,
  statuses, radar axes, readiness, and findings from **ONE canonical backend
  evaluation pipeline** in `blip/core/analyzer.py` + `blip/gui/web_api.py`.
- NEVER re-implement separate score, status, avg/max latency, or readiness math
  inside `blip/gui/web/app.js` or `blip/reporting/report_generator.py`.

## 2. Hard Edge-Case Invariants (Never Falsely Score 100)
- **Zero-host / All-unreachable:** If `devices` is empty or `0` devices are
  reachable, `health_score` MUST be `0` (`"Poor"`), latencies MUST be `None`
  (displayed as `"—"`, NEVER `0 ms`), and all Activity Readiness must be
  `"Not ready"`.
- **Self-only scan:** If ONLY `This PC` responded (no router/gateway or peers
  responded), do NOT report `100 / 100 Excellent`—cap score and warn clearly
  that no router/peer devices responded.
- **LAN OK, No Internet / WAN Down:** Integrate lightweight WAN/DNS status
  (from `troubleshooter.py` / scan connectivity probe) into the ground truth.
  When the router responds on LAN (`2 ms`) but WAN/DNS is unreachable (`no data`):
  - `Video calls`, `Online gaming`, `HD streaming`, and `Web browsing` CANNOT
    be `"Ready"` (mark `"Not ready"` with `"No internet connection (LAN only)"`).
  - Overall `health_score` and verdict MUST reflect the missing internet link
    (capped below `"Good"` / `"Excellent"`, e.g. `<= 55 Fair` or `"Poor"` with a
    clear `"Router reachable, but no internet connection"` verdict and insight).
- **Never coerce `None` latency to `0`:** Treat `None` as missing/unreachable
  throughout `scanner.py`, `analyzer.py`, `db_manager.py`, `web_api.py`, and
  `report_generator.py`.

## 3. Cross-Feature State Synchronization
- Mutating state in one place MUST update the shared ground truth everywhere:
  - `rename_device()` -> updates Devices, Security, Live Watch, Insights, Reports.
  - `scan_device_ports()` -> updates Security findings AND recalculates the
    `Security` radar axis, `Score breakdown`, `Health Score`, and `Reports`.
  - `mark_finding_expected()` -> recalculates `Security` score & `Priority actions`
    so acknowledged findings no longer penalize or clutter active risks.
  - `run_quick_troubleshoot()` -> updates shared WAN/DNS connectivity state on
    Dashboard, Activity Readiness, Insights, and Reports.

## 4. Safety & Compatibility Boundaries
- Keep `validate_scan_network()` and `scan_ports()` strictly private-IPv4 only.
- Fixed outbound check (`1.1.1.1` / `8.8.8.8` + `google.com` DNS) stays strictly
  inside `troubleshooter.py` (never arbitrary public scanning).
- Preserve Windows `ping.exe` fallback (`CREATE_NO_WINDOW`), safe `PRAGMA
  table_info` SQLite migrations, and PyInstaller `paths.py` resolution.