# BLIP Visual & UI Design System Specification (macOS Desktop)

**Version:** 3.0 — Dense Pointer-First macOS Desktop Design System
**Target Platforms:** Windows 11 (`pywebview` / Edge WebView2) primary HTML/CSS/SVG UI, with `--tk` fallback (`app_window.py`) and HTML/PDF report parity (`report_generator.py`).

---

## 1. Visual Philosophy & Core Aesthetic

BLIP uses a **dense, pointer-first macOS desktop** aesthetic optimized for mouse precision, scannable telemetry, and zero visual clutter:

- **3-Region Fixed Application Shell:**
  1. **Left Sidebar (`216px` fixed, collapses to `56px` icon-only rail with tooltips on narrow viewports `< 900px`):** Translucent blurred material (`backdrop-filter: blur(20px) saturate(1.6)`), grouped navigation under quiet gray section headers (`"Monitor"`: Dashboard, Devices, Live Watch; `"Tools"`: Reports, Security), compact hoverable rows (`6px` radius) with an accent-filled selected pill, and a bottom **Light | Dark** segmented theme control.
  2. **Top Toolbar (`48px` fixed height):** Active page title on the left and page-specific primary/secondary actions on the right (at most **one** filled accent primary button per view).
  3. **Scrollable Content Region (`overflow-y: auto`) + Thin Fixed Bottom Status Bar (`30px`):** Only the content region scrolls; the window itself never scrolls. The bottom status bar displays idle network telemetry (last scan time, device count, gateway IP, and CIDR subnet) and transitions cleanly into a slim `X / N` progress bar + status indicator + Cancel button during scans.
- **No Unnecessary Chrome:** Clean hairline `1px` borders, subtle layered elevation, zero heavy dark ink blocks, zero vertical accent bars (`border-l-4`), and zero emojis in UI or report chrome.
- **100% Offline Self-Contained:** Zero external fonts, zero CDN links, and zero inline external image URLs.

---

## 2. Design Tokens

### 2.1 Strict 4px Spacing Scale
All layout gaps, padding, margins, and shell spacing strictly follow the 4px grid:

| Token | Value | Typical Usage |
|---|---|---|
| `--space-1` | `4px` | Micro gaps, icon-to-label spacing, tight pill padding |
| `--space-2` | `8px` | Control spacing, segmented controls, compact cell gaps |
| `--space-3` | `12px` | Card internal gaps, list item padding, section spacing |
| `--space-4` | `16px` | Consistent content region padding, standard card padding |
| `--space-5` | `24px` | Major section breaks, modal body spacing |
| `--space-6` | `32px` | Empty state / spacious dialog framing |

### 2.2 Geometry & Nested Radii
Nested radius is always smaller than its parent container radius:

| Token | Value | Components |
|---|---|---|
| `--radius-control` | `6px` | Buttons, inputs, search fields, nav rows, badges, tooltips, table cells |
| `--radius-card` | `9px` | Cards, grouped lists, data tables, banners, radar & trend containers |
| `--radius-dialog` | `12px` | Modals, sheets, drawers, floating panels |
| `--radius-pill` | `9999px` | Status pills, segmented thumbs, progress track |

### 2.3 Typography & Text Contrast Hierarchy
- **Font Stack:** `"Inter", "Segoe UI Variable", "Segoe UI", system-ui, -apple-system, sans-serif` (using local `@font-face` only if `.woff2` assets exist in `blip/gui/web/assets/fonts/`).
- **Monospace Stack:** `"Cascadia Mono", "Consolas", "SFMono-Regular", ui-monospace, monospace`
- **Scale:**
  - Body text: `13px` (`--text-body`)
  - Card / section headings: `13px–15px` semibold (`600`)
  - Toolbar page title: `15px` semibold (`600`)
  - Labels & captions: `11px–12px` (`--text-label`, `--text-caption`)
  - All telemetry numbers (IPs, latencies, packet loss, counts, health score): `font-variant-numeric: tabular-nums`
- **Strictly 3 Text Contrast Levels:**
  - **Primary (`--text`):** Light `#1C1C1E` / Dark `#F2F2F7`
  - **Secondary (`--text-secondary`, ~55%):** Light `rgba(28, 28, 30, 0.58)` (`#6E6E73`) / Dark `rgba(242, 242, 247, 0.60)` (`#A3A3A9`)
  - **Tertiary (`--text-tertiary`, ~30%):** Light `rgba(28, 28, 30, 0.36)` (`#98989D`) / Dark `rgba(242, 242, 247, 0.38)` (`#6E6E75`)

### 2.4 Surfaces, Hairlines & Layered Shadows
- **Light Mode:**
  - Window canvas: `#F5F5F7` (off-white)
  - Card / elevated surface: `#FFFFFF`
  - Inset / subtle well: `#F9F9FB`
  - Sidebar material: `rgba(236, 236, 239, 0.78)` with blur (`#ECECEF` fallback)
  - Hairline borders: `rgba(0, 0, 0, 0.09)` (`#E2E2E6` hex equivalent in Python)
- **Dark Mode (Layered Grays — never `#000000`):**
  - Window canvas (darkest): `#161618`
  - Sidebar material: `rgba(27, 27, 31, 0.82)` (`#1B1B1F` fallback)
  - Card surface (elevated lighter gray): `#202024`
  - Inset / raised surface: `#27272C`
  - Hairline borders: `rgba(255, 255, 255, 0.10)`
- **Layered Elevation Shadows:**
  - Resting Card (`--shadow-card`): subtle ambient + 1px definition shadow
  - Raised Popover / Tooltip (`--shadow-popover`): medium floating elevation
  - Modal / Dialog (`--shadow-dialog`): crisp deep layered desktop shadow

### 2.5 Accent & Semantic Status Palette
- **Single Primary Accent (active nav pill, primary CTA, focus rings, interactive links):**
  - Light: `#007AFF` (hover `#0066D6`, active `#0055B8`, soft `rgba(0, 122, 255, 0.12)`)
  - Dark: `#0A84FF` (hover `#2994FF`, active `#0070E0`, soft `rgba(10, 132, 255, 0.16)`)
- **Semantic Status Colors (strictly reserved for real health/status signals):**
  - **Healthy / Good:** Light `#1E8E3E` (`#EAF8EE` bg) / Dark `#30D158`
  - **Warning / Slow:** Light `#B25000` (`#FFF4E5` bg) / Dark `#FF9F0A`
  - **Critical / Unreachable:** Light `#D70015` (`#FFECEB` bg) / Dark `#FF453A`

### 2.6 Motion & Accessibility
- **Transitions:** `150ms–220ms cubic-bezier(0.2, 0.8, 0.2, 1)` (`ease-out`) on hover, focus, theme switch, and view state transitions.
- **Reduced Motion:** `@media (prefers-reduced-motion: reduce)` disables non-essential transitions and animations.
- **Keyboard Focus:** Crisp `2px` `--focus-ring` (`rgba(0, 122, 255, 0.35)`) on `:focus-visible`.

---

## 3. Shared Python Palette (`blip/gui/theme.py`)

`blip/gui/theme.py` preserves all existing keys in `C`, `RGB`, and `SP` so `--tk` (`app_window.py`, `styles.py`) and PDF/HTML reports (`report_generator.py`) stay cleanly synchronized with the Light Mode macOS desktop palette (`canvas: #F5F5F7`, `sidebar_bg: #ECECEF`, `border: #E2E2E6`, `text: #1C1C1E`, `text_secondary: #6E6E73`, `text_muted: #98989D`, `primary: #007AFF`).

---

## 4. HTML & PDF Report Export Parity

- Both HTML (`templates/report_template.html`) and PDF (`blip/reporting/report_generator.py`) inherit the Light Mode tokens from `theme.py` (`#F5F5F7`/`#FFFFFF`, `#E2E2E6` hairlines, `#007AFF` accent, semantic pills, `tabular-nums`, zero `border-l-4`, zero emojis).
- Reports preserve all course-required sections: date/time, network IP + CIDR subnet, device inventory (`Hostname`, `IP Address`, `Average Latency`, `Maximum Latency`, `Packet Loss`), 5-axis summary, priority actions, and all 4 security recommendations.
