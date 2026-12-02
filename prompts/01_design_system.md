# BLIP Design System

> **Instruction to GitHub Copilot:** You are a Senior Apple Human Interface Designer and Frontend Engineer. This file is the single source of truth for BLIP's visual identity across `blip/gui/web/` (`pywebview` Edge WebView2), `blip/gui/theme.py`, `blip/reporting/report_generator.py`, and `templates/report_template.html`. Do not invent colors, radii, fonts, or decorative copy. Legacy `--tk` (`app_window.py`) remains untouched as a fallback.

---

## 1. Design Philosophy & Strict Anti-Slop Rules

**Aesthetic:** Crisp iOS / macOS utility craftsmanship—tactile, airy, typographically disciplined, and calm. Think Apple Health + macOS Network Utility, never a generic SaaS dashboard or hacker terminal.

### Core Rules
1. **Grouped Canvas, Zero Card Shadows (Light Mode):** Hierarchy comes from `#FFFFFF` inset grouped surfaces resting on `#F2F2F7` (`systemGroupedBackground`), not heavy drop shadows or glowing borders.
2. **Authentic Vibrancy Only Where It Belongs:** Apply `backdrop-filter: blur(20px) saturate(150%)` **strictly** to sticky top bars, floating toolbars, and sheet headers—never on data cards.
3. **One System Tint (`#007AFF` / `#0A84FF`):** Use iOS System Blue exclusively for primary actions, active states, links, toggles, and primary chart data. Reserve green/amber/red strictly for health semantics.
4. **Weight & Opacity Over Rainbow Clutter:** Establish hierarchy via font weight (`600`/`700` vs `400`) and opacity (`--text-secondary`) rather than colored text or decorative pills.
5. **Restrained, Zero-Fluff Copy:** No cliché eyebrows (`"NETWORK INTELLIGENCE"`), no redundant subtitles under obvious titles, and **zero emojis** anywhere in the UI. Every status uses **color + glyph/icon + concise word**.

### Strict Anti-Slop Bans
- **NO** `blur-3xl` radial gradient orbs, mesh blobs, neon glows, or dot-grid hero backgrounds.
- **NO** thick colored left-borders (`border-l-4`) on cards or banners.
- **NO** repetitive 3-column SaaS card grids when an **iOS Inset Grouped List** (`divide-y`) with leading icon, primary label, trailing value, and `›` chevron is cleaner.
- **NO** desktop hover bloat (`hover:scale-105`); use subtle tactile press physics (`active: scale(0.98); opacity: 0.82`).
- **NO** external CDN scripts, external CSS, or Google Fonts `<link>` tags (app must run **100% offline**).

---

## 2. Typography & Optical Metrics

### 2.1 Offline Font Stack
```css
--font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text",
             "Segoe UI Variable", "Segoe UI", "Inter", system-ui, sans-serif;
--font-mono: ui-monospace, "SF Mono", "Cascadia Mono", Consolas, monospace;
```
Enable clean optical geometry globally:
```css
html {
  font-family: var(--font-sans);
  font-feature-settings: "cv02", "cv03", "cv04", "cv11";
  -webkit-font-smoothing: antialiased;
}
.tabular { font-variant-numeric: tabular-nums; }
```

### 2.2 Type Scale & Tracking
| Role | Size / Weight | Letter-Spacing | Use For |
|---|---|---|---|
| **Hero / Greeting** | `28px` / `700` | `-0.025em` | `"Here's your network review"` |
| **Page Title** | `22px` / `700` | `-0.022em` | Section headers (`Devices`, `Live Watch`, `Security`) |
| **Score Display** | `40px` / `700` | `-0.03em` + `tabular-nums` | Health Score (`0–100`) |
| **Metric Value** | `22px` / `600` | `-0.02em` + `tabular-nums` | KPI tiles (`28 ms`, `0.4%`) |
| **Card / Group Title** | `16px` / `600` | `-0.015em` | Card headers |
| **Row Primary / Body** | `14px` / `400` (`500`–`600` strong) | `-0.005em` | List labels, insights, descriptions |
| **Caption / Meta** | `12px` / `500` | `+0.01em` | Timestamps, table headers, units |
| **Micro Pill** | `11px` / `600` | `+0.02em` | `NEW`, status pills, axis `%` labels |

*Apply `tabular-nums` to every latency value, packet loss %, timer, host counter (`112 / 254`), and score.*

---

## 3. Color & Surface Tokens (`blip/gui/theme.py` + CSS)

### 3.1 Python Single Source of Truth (`blip/gui/theme.py`)
Keep `blip/gui/theme.py` pure Python (**zero `tkinter` or `webview` imports**) so `report_generator.py` and headless tests share exact light-mode print-safe tokens:

```python
def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

C = {
    # Light Mode (iOS Grouped Surfaces — also used for HTML/PDF reports)
    "canvas":         "#F2F2F7",   # systemGroupedBackground
    "card":           "#FFFFFF",   # secondarySystemGroupedBackground
    "card_inset":     "#F9F9FB",   # nested metric tiles / table header
    "sidebar_bg":     "#ECECF1",   # translucent-tinted light sidebar (or navy in dark)
    "sidebar_active": "#FFFFFF",
    "row_hover":      "#F5F5FA",
    "row_selected":   "#EBF4FF",
    "track":          "#E5E5EA",   # systemGray5
    "border":         "#E5E5EA",   # hairline fallback for PDF/non-rgba
    "divider":        "#E5E5EA",
    # Text
    "text":           "#1C1C1E",   # label (never pure #000000 on light)
    "text_secondary": "#636366",   # secondaryLabel
    "text_muted":     "#8E8E93",   # systemGray
    "text_disabled":  "#AEAEB2",
    # Primary System Tint (iOS Blue)
    "primary":        "#007AFF",
    "primary_hover":  "#0066D6",
    "primary_soft":   "#EBF4FF",
    "link":           "#007AFF",
    # Semantic: Healthy / Ready
    "ok_fg":          "#1E7E34",
    "ok_bg":          "#EAF9EE",
    "ok_solid":       "#34C759",
    # Semantic: Slow / Limited / Medium Risk
    "warn_fg":        "#A35700",
    "warn_bg":        "#FFF4E5",
    "warn_solid":     "#FF9500",
    # Semantic: Unreachable / High Risk
    "bad_fg":         "#C81E1E",
    "bad_bg":         "#FFECEB",
    "bad_solid":      "#FF3B30",
    # Semantic: Info / New
    "info_fg":        "#0062CC",
    "info_bg":        "#EBF4FF",
    "info_solid":     "#007AFF",
    # Neutral
    "neutral_fg":     "#636366",
    "neutral_bg":     "#F2F2F7",
    "chart_secondary":"#AEAEB2",
}

RGB = {k: hex_to_rgb(v) for k, v in C.items()}
```

### 3.2 CSS Light & Dark Variables (`blip/gui/web/styles.css`)
Light mode is the **default**; `[data-theme="dark"]` (toggled from the sidebar and persisted in `localStorage`) switches to true iOS OLED dark surfaces:

```css
:root {
  --canvas: #F2F2F7;
  --card: #FFFFFF;
  --card-inset: #F7F7FA;
  --sidebar-bg: rgba(242, 242, 247, 0.85);
  --sidebar-active: #FFFFFF;
  --topbar-bg: rgba(242, 242, 247, 0.78);
  --hover: rgba(0, 0, 0, 0.035);
  --selected: rgba(0, 122, 255, 0.10);
  --hairline: rgba(0, 0, 0, 0.08);
  --track: #E5E5EA;

  --text: #1C1C1E;
  --text-secondary: rgba(28, 28, 30, 0.65);
  --text-muted: rgba(28, 28, 30, 0.45);

  --primary: #007AFF;
  --primary-hover: #0066D6;
  --primary-soft: rgba(0, 122, 255, 0.12);

  --ok-solid: #34C759;   --ok-fg: #1E7E34;   --ok-bg: rgba(52, 199, 89, 0.14);
  --warn-solid: #FF9500; --warn-fg: #A35700; --warn-bg: rgba(255, 149, 0, 0.15);
  --bad-solid: #FF3B30;  --bad-fg: #C81E1E;  --bad-bg: rgba(255, 59, 48, 0.13);
  --info-solid: #007AFF; --info-fg: #0062CC; --info-bg: rgba(0, 122, 255, 0.12);
  --chart-secondary: #AEAEB2;
}

[data-theme="dark"] {
  --canvas: #0A0A0C;
  --card: #1C1C1E;
  --card-inset: #2C2C2E;
  --sidebar-bg: rgba(20, 20, 22, 0.86);
  --sidebar-active: #2C2C2E;
  --topbar-bg: rgba(18, 18, 20, 0.78);
  --hover: rgba(255, 255, 255, 0.05);
  --selected: rgba(10, 132, 255, 0.18);
  --hairline: rgba(255, 255, 255, 0.10);
  --track: #2C2C2E;

  --text: #F5F5F7;
  --text-secondary: rgba(245, 245, 247, 0.68);
  --text-muted: rgba(245, 245, 247, 0.46);

  --primary: #0A84FF;
  --primary-hover: #409CFF;
  --primary-soft: rgba(10, 132, 255, 0.18);

  --ok-solid: #30D158;   --ok-fg: #30D158;   --ok-bg: rgba(48, 209, 88, 0.16);
  --warn-solid: #FF9F0A; --warn-fg: #FF9F0A; --warn-bg: rgba(255, 159, 10, 0.16);
  --bad-solid: #FF453A;  --bad-fg: #FF453A;  --bad-bg: rgba(255, 69, 58, 0.16);
  --info-solid: #0A84FF; --info-fg: #64D2FF; --info-bg: rgba(10, 132, 255, 0.18);
  --chart-secondary: #636366;
}
```

---

## 4. iOS Geometry, Layout & Tactile Physics

### 4.1 Concentric Squircle Radii & Spacing
Maintain concentric radius math (`outerRadius = innerRadius + padding`):
- **Inset Grouped Cards / Containers:** `border-radius: 18px` (`padding: 20px`), `0` box-shadow in Light mode (`1px solid var(--hairline)` subtle keyline in Dark mode).
- **Nested Inset Tiles / Chart Wells:** `border-radius: 12px`.
- **Buttons & Inputs:** `border-radius: 12px`, `min-height: 44px` (`40px` acceptable only for compact topbar chips).
- **Primary Pill CTAs & Status Pills:** `border-radius: 9999px`.
- **Segmented Controls** (e.g., Trend comparison toggle `Previous Scan` | `Typical Home`, or Theme toggle): outer track `border-radius: 11px` (`padding: 3px`, `background: var(--track)`), active thumb `border-radius: 8px` (`background: var(--card)`).

### 4.2 Hairline Dividers & Tactile Interaction
- **Inset Hairline Separators:** Inside grouped lists, separate rows with `1px solid var(--hairline)` indented on the left to align with text (skipping leading icons).
- **Press Physics (All Buttons & Clickable Rows):**
  ```css
  .interactive {
    transition: transform 150ms ease-out, opacity 150ms ease-out, background-color 150ms ease;
  }
  .interactive:active {
    transform: scale(0.98);
    opacity: 0.82;
  }
  ```

### 4.3 Shell Layout & Sticky Vibrancy Bar
- **Left Sidebar (`228px` fixed, responsive collapse below `960px`):** `--sidebar-bg`, clean `"BLIP"` mark + 5 nav items (`Dashboard`, `Devices`, `Ping Test`, `Reports`, `Security`) with uniform `1.75px` stroke SVGs (`20px`), bottom Light/Dark segmented toggle, and `"Local only"` footnote. Active item uses `var(--sidebar-active)` rounded `12px` pill/row with `var(--primary)` icon + `600` weight text.
- **Sticky Greeting Header (`position: sticky; top: 0`):** `--topbar-bg` with `backdrop-filter: blur(20px) saturate(150%)` and bottom `1px solid var(--hairline)`.
  - Left: `"Here's your network review"` (`28px` bold, `-0.025em`) + concise `Last scan` chip (`Today, 3:42 PM` in `--text-muted`). No redundant eyebrow or hype copy.
  - Right: `Scan network` (Primary pill CTA, turns to inline progress + `Cancel` while active), `Download` secondary pill (opens Export PDF/HTML popover or triggers export), and `?` icon button.
- **Bottom-Sheet Style Modals (`?` Help, Rename Device):** Centered/bottom-anchored sheet (`border-radius: 24px`, `max-width: 520px`, backdrop `rgba(0,0,0,0.32)` with subtle blur), top grabber pill (`width: 36px; height: 4px; border-radius: 9999px; background: var(--track)`), clean inset grouped definitions, single `"Done"` primary pill.

---

## 5. Required Component Specs

### 5.1 Dashboard Focal Grid (Clean, Balanced)
1. **Network Health Score Card:** Animated SVG circular ring (`stroke-linecap: round`, smooth `stroke-dashoffset` transition) + count-up `0–100` score + plain status pill (`● Good`) + 3 compact tabular tiles (`Devices`, `Avg Latency`, `Packet Loss`) + 4-row **Activity Readiness** inset list (`Video Calls`, `Online Gaming`, `HD Streaming`, `Web Browsing`) showing trailing `Ready` / `Limited` / `Not ready` pill.
2. **5-Axis Radar Chart ("Network Health Summary"):** Pure inline SVG pentagon plotting **Speed**, **Stability**, **Packet Loss**, **Device Health**, and **Security** (`0–100%`). Concentric pentagon gridlines in `var(--hairline)`, translucent `var(--primary)` fill (`16%` opacity) with `2px` `var(--primary)` stroke, and crisp vertex `%` labels in semantic colors (`tabular-nums`).
3. **Insights (Icon Rows):** Inset grouped list (`divide-y`) with `20px` outlined semantic circle SVG icons (green check, amber alert, red x) and single-line plain-English observations (e.g., `"Your router is responding great (4 ms)"`). **No `border-l-4` strips.**
4. **Recommended Actions (Clickable Chevron Rows):** Inset grouped list of prioritized fixes; each row shows leading `1.75px`-stroke icon + concise action title + short reason + trailing `›` chevron. Clicking navigates directly to the target Device, 3-Hop Troubleshooter, or Security card.
5. **Score Trend Area Chart + Benchmark:** Smooth SVG path with subtle top-to-transparent `var(--primary)` gradient fill, paired with a dashed `var(--chart-secondary)` comparison line toggled via a segmented control (`vs. Last Scan` | `vs. Typical Home (80)`), plus two right-side tabular score tiles (`Your Score` vs `Benchmark`).
6. **3-Hop Troubleshooter ("Wi-Fi vs. Router vs. ISP"):** Clean 3-node horizontal stepper (`Your Wi-Fi` → `Your Router` → `Internet (ISP)`) with `Check connection` button and concise plain-English verdict + numbered fix steps underneath.

### 5.2 Devices Inset List & Latency Range Bars
- Search/filter pill + sortable column headers.
- Each row displays:
  - **Device Type Icon (`1.75px` Lucide SVG):** Inferred (`router`, `laptop`, `phone`, `tv`, `iot`, `unknown`) from `device_role`, `vendor`, and `hostname`.
  - **Identity:** Custom nickname (or hostname) + subtle vendor/role tag + `NEW` pill (`var(--primary)` bg, `#FFFFFF` text) if unfamiliar, plus IP & MAC in secondary muted text. Click/double-click opens Rename sheet.
  - **Latency Range Bar:** Compact `110px` horizontal track (`height: 6px; border-radius: 9999px`) showing healthy green zone (`0–50 ms`), acceptable zone (`50–100 ms`), and slow amber/red tail (`100+ ms`) with a crisp circular position marker + `tabular-nums` value (`42 ms` avg / `68 ms` max). Unreachable devices show `—`.
  - **Packet Loss & Status Pill:** `0%` (`tabular-nums`) + `● Healthy` / `▲ Slow` / `✕ Unreachable`.

### 5.3 Ping Test (Live Watch) & Security
- **Live Watch:** Target selector + `Start` / `Stop` pill + rolling 30-sample SVG area chart (same clean theme, dashed `100 ms` threshold line, `✕` ticks on baseline for lost packets) + `Avg`, `Max`, `Loss` tabular tiles.
- **Security:** Top `"New Devices"` grouped alert (when `is_new` > 0) + risk-sorted inset grouped port cards (`High` → `Medium` → `Info` pills, **NO** thick `border-l-4` strips—rely on clean semantic pill + `What this means` / `How to fix it` rows).

### 5.4 Motion, Skeletons & Empty States
- **Motion:** Card entrance fade + `6px` upward settle (`220ms cubic-bezier(0.22, 1, 0.36, 1)`), animated SVG score ring + count-up (`600ms`), and smooth chart transitions. Respect `prefers-reduced-motion`.
- **Skeleton Shimmer:** During active scans, show soft pulsing shimmer blocks matching exact card and row dimensions (`background: linear-gradient(90deg, var(--track) 25%, var(--card-inset) 50%, var(--track) 75%)`).
- **Centered iOS Empty States:** Muted `36px` `1.75px`-stroke icon, `16px` semibold title, 1-line muted subtitle, and one tinted `var(--primary)` pill button (`Scan network` / `Start` / `Check connection`).

---

## 6. HTML & `fpdf2` Report Parity

Keep exported HTML (`templates/report_template.html`) and PDF (`blip/reporting/report_generator.py`) visually aligned with Light Mode tokens in `blip/gui/theme.py`:
- Clean `#FFFFFF` cards on `#F2F2F7` HTML background (print `@media print` switches background to `#FFFFFF`, hides interactive controls, preserves pill colors).
- Rounded `16px` HTML cards (`1.5mm` corners in `fpdf2`), `1px` hairline `#E5E5EA` borders, **no `border-l-4` thick strips**, same status words (`Healthy`, `Slow`, `Unreachable`), tabular numerals, both **Average Latency** and **Maximum Latency** columns, Top 3 Actions, and Plain-English Glossary.
- Zero external assets in HTML; sanitize non-Latin1 glyphs safely in `fpdf2` (draw status dots/triangles via `ellipse`/`polygon`).