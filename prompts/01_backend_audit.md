# Step 1: Deep Backend & Interconnection Audit (Read-Only Report)

Follow `#file:prompts/00_backend_guardrails.md`. Inspect every backend, bridge,
and frontend consumer file:
- `blip/core/scanner.py`
- `blip/core/troubleshooter.py`
- `blip/core/oui_lookup.py`
- `blip/core/analyzer.py`
- `blip/database/db_manager.py`
- `blip/reporting/report_generator.py`
- `blip/gui/web_api.py`
- `blip/gui/web/app.js`

Do NOT edit files yet. Audit and list every confirmed bug or gap with exact
`file:symbol` references across these 5 checks:

1. **Empty / Self-Only / All-Unreachable / `None`-Latency Edge Cases:**
   - Check where `None` or missing `avg_latency`/`max_latency` is coerced to `0`.
   - Check what `calculate_network_health()`, radar axes, and `activity_readiness`
     return for `[]`, `[all_unreachable]`, and `[only_this_pc]`.
2. **LAN-Connected Without Internet (WAN Down / No Data):**
   - Trace what happens when local router pings at `2 ms` (`0%` loss) while
     `1.1.1.1`/DNS is unreachable. Does Dashboard still return `100` and `"Ready"`?
3. **Cross-Module Math Consistency:**
   - Compare how `analyzer.py`, `web_api.py`, `report_generator.py`, and `app.js`
     compute `health_score`, `avg_latency`, `max_latency`, `packet_loss`,
     `stability` spread, `device_count`, and `score` labels (`90+`/`75–89`/`50–74`/`<50`).
   - Flag any duplicate or contradictory calculations.
4. **Cross-Page State Sync:**
   - Check whether `scan_device_ports()`, `mark_finding_expected()`,
     `rename_device()`, and `run_quick_troubleshoot()` recalculate dependent
     metrics (`Security` radar axis, `Health Score`, `Priority actions`, `Reports`).
5. **Windows Ping / ARP / DB / Threading Edge Cases:**
   - Check `ping.exe` regex for `<1ms` (`time<1ms`), localized/unexpected output,
     `Request timed out`, empty ARP table, disconnected NIC (`psutil`), concurrent
     scan/Live Watch race conditions, and `db_manager.py` SQLite persistence of
     `wan_reachable` or `open_ports` across restarts.

Output a prioritized defect list (`CRITICAL`, `HIGH`, `MEDIUM`) with exact
file and symbol citations.