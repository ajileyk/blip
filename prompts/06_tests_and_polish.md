# Task Prompt 5: Unit Tests & Edge-Case Verification

Inspect existing tests before editing:
- `tests/test_scanner.py`
- `tests/test_analyzer.py`
- `tests/test_database.py`

Follow `prompts/00_guardrails.md`. All tests must be fast, deterministic, and
mock network/subprocess calls (never requiring live Wi-Fi or admin rights).

1. **Extend `tests/test_scanner.py`:**
   - Test `discover_devices()` early exit when `cancel_event` is set and verify
     `progress_cb` invocation.
   - Test Windows `ping.exe` fallback parsing when `icmplib` raises permission error.
   - Verify `validate_scan_network()` and `scan_ports()` still reject public IPs.

2. **Extend `tests/test_analyzer.py`:**
   - Test `calculate_network_health()` bounds (0–100) and `activity_readiness` states.
   - Test `flag_new_devices()` (empty baseline vs. returning MAC vs. new MAC).
   - Test `analyze_open_ports()` for risky ports (`23`, `445`, `3389`) and unknown ports.
   - Test `generate_action_plan()` returns at most 3 prioritized actions and a trend string.

3. **Extend `tests/test_database.py`:**
   - Test migrating an older schema DB (without `health_score` or `device_profiles`
     table) in `tmp_path`, verifying zero errors and preserved data.
   - Test `set_device_nickname()` persistence and `get_previous_scan_summary()`.

4. **Create `tests/test_troubleshooter.py`:**
   - Test `oui_lookup.lookup_vendor()` (colon/hyphen formats, case-insensitivity, unknown).
   - Test `run_quick_troubleshoot()` mocked outcomes for `adapter`, `router`, `isp`,
     `dns`, and `none` (all healthy).

5. **Create `tests/test_reporting.py`:**
   - Test HTML output from `report_generator.py` includes `Max Latency`, Top 3 Actions,
     and Glossary; verify `fpdf2` PDF export produces a non-empty valid PDF in `tmp_path`
     (even with non-Latin1 characters in nicknames); test `format_support_summary()`.

6. Verify `requirements.txt` includes all runtime/test dependencies (`icmplib`,
   `psutil`, `matplotlib`, `Jinja2`, `fpdf2`, `pytest`) and run `python -m pytest`.