# Step 3: Edge-Case & Ground-Truth Regression Tests

Follow `#file:prompts/00_backend_guardrails.md`. Update `#file:tests/test_scanner.py`,
`#file:tests/test_analyzer.py`, `#file:tests/test_database.py`,
`#file:tests/test_troubleshooter.py`, `#file:tests/test_reporting.py`, and
`#file:tests/test_web_api.py` with fast mocked tests covering:

1. Empty device list `[]` -> `health_score == 0`, `"Poor"`, `avg_latency_ms is None`,
   all activities `"Not ready"`.
2. All devices unreachable (`avg_latency=None`, `packet_loss=100`) -> `health_score == 0`,
   `"Poor"`, latencies stay `None` (not `0 ms`).
3. Self-only scan (`This PC` at `1 ms`, no router/peers) -> capped score, not `100`.
4. **LAN OK + WAN down (`Router` `2 ms / 0% loss`, `internet_reachable=False`)**:
   - Score is capped (never `100` or `"Excellent"` / `"Good"`).
   - `activity_readiness` marks internet activities `"Not ready"` with clear reason.
   - Verdict & Insights explain `"Router reachable, no internet connection"`.
5. `ping.exe` Windows `<1ms` (`Reply from ... time<1ms`) parses cleanly as `<= 1.0 ms`.
6. Cross-feature interconnection:
   - `scan_device_ports()` finding port `23` lowers `Security` radar axis and
     updates Dashboard/Reports ground truth; `mark_finding_expected()` restores it.
   - `rename_device()` updates Devices, Security, Live Watch, Insights, and Reports.
   - `run_quick_troubleshoot()` finding WAN back online updates ground truth cleanly.
   - Dashboard, `web_api`, HTML report, and PDF report all display the exact same
     score, status label, avg latency, max latency, and packet loss.

Run `python -m compileall main.py blip tests` and `python -m pytest -v`.