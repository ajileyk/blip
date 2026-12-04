# Step 2B: Full IEEE OUI Registry, Randomized-MAC Detection & Multicast Filtering

Follow `#file:prompts/00_backend_guardrails.md`. Inspect `#file:blip/core/paths.py`,
`#file:blip/core/oui_lookup.py`, `#file:blip/core/scanner.py`,
`#file:blip/database/db_manager.py`, `#file:blip/gui/web_api.py`,
`#file:blip/gui/web/index.html`, `#file:blip/gui/web/app.js`, and
`#file:tests/test_troubleshooter.py`.

1. **Developer Build Script (`tools/update_oui.py` — dev-only, never run at runtime):**
   - Download IEEE public CSVs (`MA-L` `oui.csv`, `MA-M` `mam.csv`, `MA-S` `oui36.csv`
     from `standards-oui.ieee.org`) with a clear `User-Agent` and timeout.
   - Clean legal suffixes cleanly even without spaces after commas (e.g., `CO.,LTD.`,
     `Inc.`, `Corp.`, `LLC`, `GmbH`, `Technologies`), convert ALL-CAPS names to title
     case, and apply a small vendor-name alias map (`TP-Link`, `ASUS`, `Intel`, `Apple`,
     `Samsung`, `Huawei`, `Xiaomi`, `Realtek`, `Espressif`, etc.).
   - Write minified `blip/data/oui.json` as `{"built": "YYYY-MM-DD", "entries": {...}}`
     keyed by uppercase hex prefix (6, 7, or 9 chars).

2. **Upgrade `blip/core/oui_lookup.py` (PyInstaller-safe & Backward-Compatible):**
   - Resolve `blip/data/oui.json` via `get_resource_root() / "blip" / "data" / "oui.json"`
     with `@lru_cache(maxsize=1)` and safe empty fallback if `oui.json` is absent.
   - Add `get_oui_registry_meta() -> dict` returning `{"built": str | None, "count": int}`.
   - Implement `lookup_vendor_info(mac_address: str | None, user_override: str | None = None) -> dict`:
     1) If `user_override` is non-empty -> `{"vendor": user_override, "source": "user", "randomized": False}`.
     2) Strip non-hex chars, uppercase, reject if length != 12 -> `source="invalid"`.
     3) Check multicast/broadcast FIRST (`int(h[:2], 16) & 0x01` or `h == "FFFFFFFFFFFF"`) -> `{"vendor": None, "source": "multicast", "randomized": False}`.
     4) Check locally administered / randomized MAC (`int(h[:2], 16) & 0x02`) -> `{"vendor": "Private Wi-Fi address", "source": "private", "randomized": True}`.
     5) Match longest IEEE prefix first (`9`, then `7`, then `6` chars) -> `source="ieee"`, else `source="unknown"`.
   - Keep `lookup_vendor(mac_address: str | None) -> str` returning the display string
     (`info["vendor"] or "Unknown Vendor"`) so all existing callers stay compatible.

3. **Scanner, DB Override & Device-Type Hints (`scanner.py`, `db_manager.py`, `web_api.py`):**
   - In `scanner.py`: skip multicast/broadcast MAC entries when parsing `arp -a`
     (`source == "multicast"`), and skip OUI vendor guesswork when a device is tagged
     `This PC` or `Main Router`? (still store real vendor if known, or prioritize role).
     Attach `vendor`, `vendor_source`, and `randomized_mac` on discovered devices.
   - In `db_manager.py`: add `vendor_override TEXT` column to `device_profiles` via
     `PRAGMA table_info` (never treating legacy auto-saved `"Unknown Vendor"` as a user
     override), add `set_device_vendor(mac_address, vendor_override)`, and hydrate
     `vendor_override` cleanly alongside nicknames on load and rescan.
   - In `web_api.py`: improve `device_type` inference using vendor + hostname patterns
     (`iPhone`, `Galaxy`, `DESKTOP-`, `LAPTOP-`, `ESP_`, `Printer`, etc.) + open ports
     (`9100` -> printer/iot, `554` -> camera/iot, `62078` -> phone), and return
     `oui_built` date in `get_initial_state()`.
   - In the Devices Inspector UI (`index.html` / `app.js`): show a subtle inline hint
     when `randomized_mac` is True (`"Private Wi-Fi address — device rotates its MAC for privacy"`),
     allow editing/clearing a custom Vendor override cleanly inside the Inspector, and
     show `"Vendor registry: <built>"` quietly in the Dashboard `?` popover or Reports details.

4. **PyInstaller & Tests:**
   - Ensure `build_exe.ps1` / packaging instructions include `--add-data "blip/data;blip/data"`.
   - Add mocked unit tests in `tests/test_troubleshooter.py` (or `tests/test_oui_lookup.py`)
     covering: `0x01` multicast/broadcast before `0x02`, `0x02` randomized MAC detection,
     longest-prefix `9 -> 7 -> 6` precedence, `user_override` precedence, and `arp -a`
     multicast filtering.