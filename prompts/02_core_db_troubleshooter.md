# Task Prompt 1: Database Migration, OUI Lookup, Cancelable Scanner & 3-Hop Troubleshooter

Inspect these exact files before editing:
- `blip/database/db_manager.py`
- `blip/core/scanner.py`
- `blip/core/__init__.py`

Follow `prompts/00_guardrails.md` and `docs/system-design.md`.

1. **Migrate `blip/database/db_manager.py` (Safe for existing `blip_history.db`):**
   - Inspect existing columns via `PRAGMA table_info(...)` on init:
     - Add to `scans` if missing: `health_score INTEGER`, `avg_latency REAL`, `packet_loss REAL`.
     - Add to `devices` if missing: `vendor TEXT`, `device_role TEXT`, `is_new INTEGER DEFAULT 0`.
   - Create `device_profiles (mac_address TEXT PRIMARY KEY, nickname TEXT, vendor TEXT, first_seen TEXT, last_seen TEXT)`.
   - Keep existing `save_scan(...)` and query methods working with existing callers,
     while accepting optional new fields with safe defaults.
   - Add methods:
     - `get_known_macs() -> set[str]`
     - `get_nicknames() -> dict[str, str]`
     - `set_device_nickname(mac_address: str, nickname: str) -> None`
     - `upsert_device_profiles(devices: list[dict], timestamp: str) -> None`
     - `get_previous_scan_summary(exclude_scan_id: str | None = None) -> dict | None`

2. **Create `blip/core/oui_lookup.py`:**
   - Offline dictionary mapping ~80–100 common consumer & networking OUI prefixes
     (`XX:XX:XX`, uppercase) to vendor names (Apple, Samsung, Intel, Realtek,
     TP-Link, Asus, D-Link, Linksys, Netgear, Xiaomi, Huawei, Oppo, Vivo,
     Espressif, Raspberry Pi, Sony, Microsoft, Dell, HP, Lenovo, etc.).
   - Implement `lookup_vendor(mac_address: str | None) -> str` handling colon/hyphen
     formats and returning `"Unknown Vendor"` when missing/unrecognized.

3. **Create `blip/core/troubleshooter.py`:**
   - Implement `get_default_gateway() -> str | None` via Windows `ipconfig` or
     `route print` using `subprocess.run` (with `CREATE_NO_WINDOW`).
   - Implement `run_quick_troubleshoot() -> dict` reusing ping helpers from
     `blip/core/scanner.py` for 3 hops:
     1) Local adapter check (`psutil.net_if_stats()` / active IP check)
     2) Default gateway ping (avg/max latency & packet loss)
     3) External probe ping (`1.1.1.1`, fallback `8.8.8.8`) + DNS resolution
        (`socket.gethostbyname("google.com")`)
   - Return structured diagnosis: `fault_layer` (`"none" | "adapter" | "router" | "isp" | "dns"`),
     `verdict_title`, `explanation`, `recommended_actions: list[str]`, and `hops: dict`.

4. **Update `blip/core/scanner.py`:**
   - Add optional `progress_cb=None` and `cancel_event: threading.Event | None = None`
     to `discover_devices(...)` while preserving all existing behavior when omitted.
   - Emit `progress_cb(completed, total, active_count)` safely as hosts finish,
     and stop scheduling/waiting early when `cancel_event.is_set()`.
   - Enrich discovered device dicts with `vendor` (via `oui_lookup.lookup_vendor`)
     and `device_role` (`"This PC"`, `"Main Router"`, or `"Local Device"` using
     local IP and `get_default_gateway()`).
   - Keep `validate_scan_network()` and `scan_ports()` strictly private-IPv4 only.

Do NOT edit `blip/gui/app_window.py` or `blip/reporting/report_generator.py` yet.