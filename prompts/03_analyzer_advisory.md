# Task Prompt 2: Health Score, Activity Readiness, New-Device Diff & Port Advisor

Inspect `blip/core/analyzer.py` and `tests/test_analyzer.py` before editing.
Follow `prompts/00_guardrails.md` and `prompts/01_design_system.md`.

Keep `classify_status(...)` and all existing public functions/tests intact, and
add these functions to `blip/core/analyzer.py`:

1. **`calculate_network_health(devices: list[dict]) -> dict`:**
   - Compute a `score` (`0–100` int) and `label` (`"Excellent"`, `"Good"`,
     `"Fair"`, `"Needs Attention"`) based on average latency, max latency, packet
     loss, and ratio of reachable vs. unreachable devices.
   - Return `activity_readiness` dict for `video_calls`, `online_gaming`,
     `hd_streaming`, and `web_browsing`, each with
     `Each returning {"status": "Ready" | "Limited" | "Not ready", "reason": str}.`.

2. **`flag_new_devices(devices: list[dict], known_macs: set[str]) -> list[dict]`:**
   - Set `device["is_new"] = True` when a device's normalized MAC is non-empty
     and not in `known_macs` (if `known_macs` is empty, treat as initial baseline
     so every device is not falsely flagged as an intruder).

3. **`analyze_open_ports(open_ports: list[int]) -> list[dict]`:**
   - Map common ports (`21, 22, 23, 25, 53, 80, 135, 139, 443, 445, 3306, 3389, 5900, 8080`)
     to `{"port": int, "service": str, "risk": "High" | "Medium" | "Info", "plain_meaning": str, "fix_step": str}`.
   - Provide a sensible generic fallback dict for other open port numbers.

4. **`generate_action_plan(devices: list[dict], previous_summary: dict | None = None) -> dict`:**
   - Aggregate weak connectivity alerts, unreachable hosts, newly detected devices,
     port advisories (via `analyze_open_ports`), and general firewall/password tips.
   - Return:
     - `health`: output of `calculate_network_health(devices)`
     - `top_actions`: list of up to 3 prioritized plain-English action strings
     - `trend_summary`: comparison string vs. `previous_summary` (or `"First recorded scan baseline."`)
     - `recommendations`: structured list of security/connectivity findings with severity and fix steps.

Do NOT modify GUI or reporting files in this step.