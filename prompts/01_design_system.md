# BLIP Design System (`prompts/01_design_system.md`)

> **Instruction to GitHub Copilot:** This file is the single source of truth for BLIP's visual identity. Every UI, chart, HTML report, and PDF report you generate **must** use the tokens, sizes, and rules below. Do not invent colors, fonts, or spacing values. If a value you need is missing, pick the closest token and leave a `# TODO(design)` comment instead of improvising.

**App:** BLIP — Windows 11 desktop app, Python 3.12–3.13, standard `tkinter` + `ttk` (`clam` theme) only.
**Surfaces that must look identical in spirit:** Tkinter/`ttk` (Segoe UI) · Matplotlib (`FigureCanvasTkAgg`) · Jinja2 HTML report · `fpdf2` PDF report.
**Suggested module:** `blip/gui/theme.py` holds every token in this file; all other modules import from it.

---

## 1. Design Philosophy & Aesthetic Direction

**Mood:** a calm, modern, trustworthy consumer diagnostic tool, closer to a clean "health check-up" app than a hacker terminal or a legacy Windows form.

### 5 strict rules

1. **Light canvas, one dark anchor.** The main canvas and cards are light and airy. Only the left sidebar is deep navy. Never make the whole app dark.
2. **One accent, many meanings reserved for status.** Electric blue (`primary`) is used only for primary actions, selection, links, and chart data. Green / amber / red are reserved **exclusively** for health status. Never use them decoratively.
3. **Layer with contrast and 1px borders, not effects.** Hierarchy comes from: navy sidebar → light-gray canvas → white cards → faint inset tiles. No gradients, no drop shadows, no 3D bevels, no RGBA. A 1px border plus a 1px "lift" line under cards replaces shadows.
4. **Status is never color alone.** Every status shows **color + glyph + plain word** (for example `● Healthy`, `▲ Slow`, `✕ Unreachable`). This keeps it accessible and print-safe in grayscale.
5. **One hero per page, generous space.** Each page has one obvious focal element (score ring, live chart, summary banner). Big numbers, small muted labels, ≥ 16 px between cards, ≥ 20 px inside cards. Dense tables still get 44 px rows. Wording is plain English; no jargon without a gloss.

### What was adopted from the reference screenshot (LabsAI) and how it is translated

| Reference trait | Observed | BLIP translation (works in `ttk`) |
|---|---|---|
| Deep navy sidebar with highlighted active item | Navy panel, active item has a blue-tinted fill + thin border | Navy `sidebar_bg`; active item `sidebar_active` fill + 3 px left accent bar (no radius) |
| Layered panels | Cards slightly lighter than backdrop with hairline borders | White cards on `canvas`, 1 px `border` via nested frames + 1 px bottom "lift" |
| Electric blue accent | Blue primary button, blue numbers, blue data fills | `primary #3B5BFF` for buttons, key numbers, chart line |
| Semantic icons | Green / yellow / red outlined circle icons in insights | Glyph + tinted pill + colored left accent strip on cards |
| Section hierarchy | Title (medium weight) + muted subtitle + small ⓘ | `H2` card title + `caption` muted subtitle + `?` help link |
| Big KPI tiles | "236 Your Score" bordered tiles | `Metric tile`: inset bg, 1 px border, 22 pt number over 9 pt label |
| Clean chart | Soft fill under line, muted gray comparison series, minimal axes | Matplotlib: no spines, dashed light grid, 8 % fill, gray secondary series |
| Row lists with dividers and chevrons | Subtle horizontal separators between list rows | 1 px `divider` between rows, `›` chevron glyph in `text_muted` |
| **Deliberately NOT copied** | Dark canvas, glow, glassy translucency, tiny 8–9 px text | Replaced with light canvas, flat fills, ≥ 9 pt text for readability and print |

---

## 2. Color Tokens

### 2.1 Single source of truth (`blip/gui/theme.py`)

```python
# blip/gui/theme.py  — all other modules import from here. Never hardcode hex elsewhere.  Keep blip/gui/theme.py (C, RGB, SP) and blip/gui/copy.py pure Python with NO import tkinter so blip/reporting/report_generator.py and headless pytest tests can import colors and copy cleanly. Put Tkinter-specific helpers (apply_blip_theme, Card, pill, dp) inside blip/gui/styles.py (or app_window.py).

def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

C = {
    # Sidebar (the only dark surface)
    "sidebar_bg":        "#0F1B3D",
    "sidebar_hover":     "#17285A",
    "sidebar_active":    "#1F3373",
    "sidebar_divider":   "#25356B",
    "sidebar_text":      "#C9D3F0",
    "sidebar_text_dim":  "#8E9BC4",
    "sidebar_accent":    "#6F8BFF",
    # Surfaces
    "canvas":            "#F4F6FB",
    "card":              "#FFFFFF",
    "card_inset":        "#F8F9FD",
    "row_alt":           "#FAFBFE",
    "row_hover":         "#F1F4FC",
    "row_selected":      "#E8EDFF",
    "track":             "#E7EBF5",
    # Borders
    "border":            "#E3E7F1",
    "border_strong":     "#CBD2E3",
    "divider":           "#EDF0F7",
    # Text
    "text":              "#111A33",
    "text_secondary":    "#4A5573",
    "text_muted":        "#5F6B8A",
    "text_disabled":     "#9AA3BC",
    "text_on_primary":   "#FFFFFF",
    "link":              "#2F4BE0",
    # Primary (electric blue)
    "primary":           "#3B5BFF",
    "primary_hover":     "#2F4BE0",
    "primary_pressed":   "#243BB8",
    "primary_disabled":  "#B8C4FA",
    "primary_soft":      "#E8EDFF",
    "primary_soft_border": "#C7D2FF",
    # Secondary button
    "secondary_hover_bg": "#F4F6FB",
    "secondary_hover_border": "#B6BFD8",
    "secondary_pressed_bg": "#E8EDFF",
    # Semantic: Healthy / Ready
    "ok_fg":             "#0F7A4A",
    "ok_bg":             "#E3F6EC",
    "ok_border":         "#BFE6D2",
    "ok_solid":          "#16A36A",
    # Semantic: Slow / Warn / Medium
    "warn_fg":           "#8A5A00",
    "warn_bg":           "#FFF3D6",
    "warn_border":       "#F5DDA0",
    "warn_solid":        "#C77700",
    # Semantic: Unreachable / High risk / Danger
    "bad_fg":            "#B42318",
    "bad_bg":            "#FDE8E6",
    "bad_border":        "#F7C1BB",
    "bad_solid":         "#D92D20",
    # Semantic: New / Info
    "info_fg":           "#2F4BE0",
    "info_bg":           "#E8EDFF",
    "info_border":       "#C7D2FF",
    "info_solid":        "#3B5BFF",
    # Neutral badge (offline/unknown/role tags)
    "neutral_fg":        "#4A5573",
    "neutral_bg":        "#EEF1F8",
    "neutral_border":    "#DCE1EE",
    # Chart-only
    "chart_secondary":   "#9AA6C6",
}

RGB = {k: hex_to_rgb(v) for k, v in C.items()}   # for fpdf2: pdf.set_fill_color(*RGB["ok_bg"])
```

### 2.2 Token reference (Hex + RGB + exact usage)

#### Surfaces

| Token | Hex | RGB | Use exactly for |
|---|---|---|---|
| `sidebar_bg` | `#0F1B3D` | (15, 27, 61) | Left sidebar background; PDF/HTML report header band |
| `sidebar_hover` | `#17285A` | (23, 40, 90) | Sidebar item hover |
| `sidebar_active` | `#1F3373` | (31, 51, 115) | Sidebar active item fill |
| `sidebar_divider` | `#25356B` | (37, 53, 107) | Lines inside sidebar |
| `canvas` | `#F4F6FB` | (244, 246, 251) | App background behind cards; HTML `body` background |
| `card` | `#FFFFFF` | (255, 255, 255) | Cards, top scan bar, modal, tables, chart figure background |
| `card_inset` | `#F8F9FD` | (248, 249, 253) | Metric tiles, table header row, inner callouts inside a card |
| `row_alt` | `#FAFBFE` | (250, 251, 254) | Alternate table row (very faint) |
| `row_hover` | `#F1F4FC` | (241, 244, 252) | Row hover |
| `row_selected` | `#E8EDFF` | (232, 237, 255) | Selected row / selected chip |
| `track` | `#E7EBF5` | (231, 235, 245) | Progress bar trough, ring track, empty meter |

#### Borders

| Token | Hex | RGB | Use exactly for |
|---|---|---|---|
| `border` | `#E3E7F1` | (227, 231, 241) | 1 px card outline, top bar bottom border, chart grid |
| `border_strong` | `#CBD2E3` | (203, 210, 227) | Secondary button outline, input outline, chart baseline |
| `divider` | `#EDF0F7` | (237, 240, 247) | Row separators inside cards/tables (fainter than `border`) |

#### Text

| Token | Hex | RGB | Contrast | Use exactly for |
|---|---|---|---|---|
| `text` | `#111A33` | (17, 26, 51) | ≈ 16:1 on white | Titles, values, table cell primary text |
| `text_secondary` | `#4A5573` | (74, 85, 115) | ≈ 7.6:1 | Body paragraphs, descriptions |
| `text_muted` | `#5F6B8A` | (95, 107, 138) | ≈ 5.3:1 white / 4.9:1 canvas | Captions, table headers, timestamps, units |
| `text_disabled` | `#9AA3BC` | (154, 163, 188) | decorative | Disabled labels only (never for required info) |
| `link` | `#2F4BE0` | (47, 75, 224) | ≈ 6.4:1 | Links, ghost buttons, blue text on `primary_soft` |
| `sidebar_text` | `#C9D3F0` | (201, 211, 240) | ≈ 11:1 on navy | Sidebar labels; active item uses `#FFFFFF` |
| `sidebar_text_dim` | `#8E9BC4` | (142, 155, 196) | ≈ 6:1 on navy | Sidebar footer note, version |

> Never use pure black (`#000000`) for text.

#### Buttons

| Role | Normal | Hover | Pressed | Disabled |
|---|---|---|---|---|
| **Primary** (one per view: Scan, Export PDF, Got it) | bg `primary` `#3B5BFF` (59, 91, 255), text `#FFFFFF` | bg `primary_hover` `#2F4BE0` (47, 75, 224) | bg `primary_pressed` `#243BB8` (36, 59, 184) | bg `primary_disabled` `#B8C4FA` (184, 196, 250), text `#FFFFFF` |
| **Secondary** (Cancel, Export HTML, Copy Summary) | bg `card`, 1 px `border_strong`, text `text` | bg `secondary_hover_bg` `#F4F6FB`, border `secondary_hover_border` `#B6BFD8` (182, 191, 216) | bg `secondary_pressed_bg` `#E8EDFF` | bg `card`, border `border`, text `text_disabled` |
| **Ghost / link** (View details, "? What do these numbers mean?") | no bg, text `link` | bg `row_hover` | bg `row_selected` | text `text_disabled` |
| **Danger** (only for destructive, e.g. Clear history) | bg `bad_solid` `#D92D20`, text `#FFFFFF` | darken 8 % → `#C0261A` | `#A52015` | `#F0A8A2` |

Focus ring (all interactive controls): 2 px `primary`.

#### Semantic badges (pill = tinted bg + 1 px tinted border + colored text + glyph)

| Meaning | Glyph | `fg` (text) Hex / RGB | `bg` Hex / RGB | `border` Hex / RGB | `solid` (charts, ring, accent strip) Hex / RGB |
|---|---|---|---|---|---|
| **Healthy / Ready / Low** | `●` | `#0F7A4A` (15, 122, 74) | `#E3F6EC` (227, 246, 236) | `#BFE6D2` (191, 230, 210) | `#16A36A` (22, 163, 106) |
| **Slow / Warn / Medium / Limited** | `▲` | `#8A5A00` (138, 90, 0) | `#FFF3D6` (255, 243, 214) | `#F5DDA0` (245, 221, 160) | `#C77700` (199, 119, 0) |
| **Unreachable / High risk / Not ready** | `✕` | `#B42318` (180, 35, 24) | `#FDE8E6` (253, 232, 230) | `#F7C1BB` (247, 193, 187) | `#D92D20` (217, 45, 32) |
| **New / Info** | `ⓘ` (Info) / none (NEW) | `#2F4BE0` (47, 75, 224) | `#E8EDFF` (232, 237, 255) | `#C7D2FF` (199, 210, 255) | `#3B5BFF` (59, 91, 255) |
| **Neutral (role tags, unknown)** | none | `#4A5573` (74, 85, 115) | `#EEF1F8` (238, 241, 248) | `#DCE1EE` (220, 225, 238) | `#9AA6C6` (154, 166, 198) |

**Special badge – `NEW` device:** solid `primary` bg, `#FFFFFF` text, 9 pt Semibold, uppercase, no border. It sits right after the device nickname.
**Role tags (`This PC`, `Main Router`):** Neutral pill, but `This PC` and `Main Router` may use Info styling to stand out. Use the same styling for the same role everywhere.

**Health score bands (ring and trend colors):**

| Score | Label | Color token |
|---|---|---|
| 85–100 | Excellent | `ok_solid` |
| 70–84 | Good | `ok_solid` |
| 50–69 | Fair | `warn_solid` |
| 0–49 | Needs attention | `bad_solid` |

> If the scoring module already defines bands, use those and only map them to these colors.

---

## 3. Typography & Spacing Scale

### 3.1 Fonts

Primary family: **Segoe UI** (ships with Windows 11). Weight variants in Tk are separate families: use `"Segoe UI Semibold"` for semibold and `"Segoe UI"` + `"bold"` only when Semibold is unavailable. **No other font families in the GUI.**

Enable crisp DPI scaling **before** creating the root window:

```python
import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

def dp(n: int | float) -> int:
    """Scale a 96-dpi pixel value to the current display."""
    return round(n * widget.winfo_fpixels("1i") / 96)  # root = the app's Tk instance
```

| Style | Font tuple (pt) | Color | Use |
|---|---|---|---|
| `display` | `("Segoe UI Semibold", 40)` | `text` | Health score number only |
| `metric` | `("Segoe UI Semibold", 22)` | `text` (or semantic `fg`) | Metric tiles (Avg / Max / Loss), KPI numbers |
| `h1` | `("Segoe UI Semibold", 20)` | `text` | Page title ("Dashboard") |
| `h2` | `("Segoe UI Semibold", 14)` | `text` | Card titles |
| `h3` | `("Segoe UI Semibold", 11)` | `text` | Sub-section titles, port numbers, action titles |
| `body` | `("Segoe UI", 10)` | `text_secondary` / `text` | Default text, table cells |
| `body_strong` | `("Segoe UI Semibold", 10)` | `text` | Buttons, emphasized cell values |
| `small` | `("Segoe UI", 9)` | `text_muted` | Captions, table headers, hints, timestamps |
| `small_strong` | `("Segoe UI Semibold", 9)` | semantic `fg` | Pills, badges |
| `mono` | `("Cascadia Mono", 10)` fallback `("Consolas", 10)` | `text` | IPs/MACs **only if** alignment is needed; otherwise use `body` |

Rules:
- **Minimum 9 pt** anywhere. Body is 10 pt. No all-caps paragraphs. Sentence case everywhere except `NEW` badges.
- Line spacing: keep paragraphs to ≤ 70 characters wide (`wraplength=dp(520)` in cards) and ≤ 3 lines where possible.
- Numbers always followed by a muted unit: `42` + ` ms`, `0` + `%`. Unit uses `small` / `text_muted` next to a `metric` number.
- Table numeric columns are **right-aligned**; text columns left-aligned.

### 3.2 Spacing & layout constants

```python
SP = {1: 4, 2: 8, 3: 12, 4: 16, 5: 20, 6: 24, 8: 32, 10: 40, 12: 48}   # px at 96 dpi; wrap in dp()

SIDEBAR_W        = 232
TOPBAR_H         = 64
PAGE_PAD         = 32     # canvas padding around page content
CARD_GAP         = 16     # gap between cards
CARD_PAD         = 20     # inner padding of cards
CARD_TITLE_GAP   = 12     # title → body
SECTION_GAP      = 24     # between page sections
CONTROL_H        = 36     # buttons / inputs minimum height
NAV_ITEM_H       = 44
TABLE_HEADER_H   = 36
TABLE_ROW_H      = 44     # Devices table, comfortable and scannable
TABLE_ROW_H_COMPACT = 36  # secondary tables (open ports list, history)
BANNER_PAD       = (16, 12)
MODAL_W          = 560
MIN_WINDOW       = (1100, 700)
DEFAULT_WINDOW   = (1280, 800)
```

Rhythm rules: multiples of 4. Only the values above. Inside a card: title → 12 → content; content groups separated by 16; footers separated by 16 with a `divider` line above.

### 3.3 Table readability

- Row height 44 px, header row 36 px on `card_inset` with `text_muted` 9 pt semibold labels.
- Horizontal `divider` lines only; **no vertical grid lines**. Optional alternate rows `row_alt`.
- Column padding: 16 px left/right. First column (Nickname) gets 20 px left padding.
- Default column order: **Nickname · Hostname · Role · IP · MAC · Avg Latency · Max Latency · Packet Loss · Status**.
- Hostname / MAC / vendor in `text_secondary`; nickname in `body_strong` / `text`. Empty values show `—` in `text_disabled`.

---

## 4. Tkinter / `ttk` Styling Blueprint

### 4.1 Global theme setup

```python
import tkinter as tk
from tkinter import ttk
from blip.ui.theme import C

F_BODY        = ("Segoe UI", 10)
F_BODY_STRONG = ("Segoe UI Semibold", 10)
F_SMALL       = ("Segoe UI", 9)
F_SMALL_STRONG= ("Segoe UI Semibold", 9)
F_H1          = ("Segoe UI Semibold", 20)
F_H2          = ("Segoe UI Semibold", 14)
F_H3          = ("Segoe UI Semibold", 11)
F_METRIC      = ("Segoe UI Semibold", 22)
F_DISPLAY     = ("Segoe UI Semibold", 40)

def apply_blip_theme(root: tk.Tk) -> ttk.Style:
    s = ttk.Style(root)
    s.theme_use("clam")                       # required: only "clam" allows full color control
    root.configure(bg=C["canvas"])
    root.option_add("*Font", F_BODY)

    # Global defaults (kills clam's default gray/3D look)
    s.configure(".", background=C["canvas"], foreground=C["text"], font=F_BODY,
                bordercolor=C["border"], lightcolor=C["border"], darkcolor=C["border"],
                troughcolor=C["track"], focuscolor=C["primary"], relief="flat")

    # Frames & labels (names are the contract; reuse them)
    s.configure("TFrame", background=C["canvas"])
    s.configure("Card.TFrame", background=C["card"])
    s.configure("Inset.TFrame", background=C["card_inset"])
    s.configure("Sidebar.TFrame", background=C["sidebar_bg"])
    s.configure("TLabel", background=C["canvas"], foreground=C["text_secondary"], font=F_BODY)
    s.configure("Card.TLabel", background=C["card"])
    s.configure("Inset.TLabel", background=C["card_inset"])
    s.configure("H1.TLabel", font=F_H1, foreground=C["text"])
    s.configure("H2.TLabel", background=C["card"], font=F_H2, foreground=C["text"])
    s.configure("H3.TLabel", background=C["card"], font=F_H3, foreground=C["text"])
    s.configure("Muted.TLabel", background=C["card"], font=F_SMALL, foreground=C["text_muted"])
    s.configure("Metric.TLabel", background=C["card_inset"], font=F_METRIC, foreground=C["text"])
    s.configure("Link.TLabel", background=C["card"], font=F_BODY_STRONG, foreground=C["link"])

    _buttons(s); _inputs(s); _progress(s); _scrollbar(s); _treeview(s)
    return s
```

### 4.2 Button hierarchy

**Rule: max one Primary button per view/region.** Secondary for everything else; Ghost for tertiary text actions. Buttons are flat rectangles (no radius), padding `(16, 8)`, min height 36 px, `body_strong` font, `cursor="hand2"`.

```python
def _btn(s, name, bg, fg, border, hover_bg, hover_border, pressed_bg, dis_bg, dis_fg, dis_border=None):
    s.configure(name, background=bg, foreground=fg, bordercolor=border, lightcolor=border,
                darkcolor=border, font=F_BODY_STRONG, padding=(16, 8), relief="flat",
                borderwidth=1, focuscolor=C["primary"])
    s.map(name,
          background=[("disabled", dis_bg), ("pressed", pressed_bg), ("active", hover_bg)],
          foreground=[("disabled", dis_fg)],
          bordercolor=[("disabled", dis_border or dis_bg), ("pressed", pressed_bg), ("active", hover_border)],
          lightcolor=[("disabled", dis_border or dis_bg), ("pressed", pressed_bg), ("active", hover_border)],
          darkcolor=[("disabled", dis_border or dis_bg), ("pressed", pressed_bg), ("active", hover_border)])

def _buttons(s):
    _btn(s, "Primary.TButton", C["primary"], "#FFFFFF", C["primary"],
         C["primary_hover"], C["primary_hover"], C["primary_pressed"], C["primary_disabled"], "#FFFFFF")
    _btn(s, "Secondary.TButton", C["card"], C["text"], C["border_strong"],
         C["secondary_hover_bg"], C["secondary_hover_border"], C["secondary_pressed_bg"],
         C["card"], C["text_disabled"], C["border"])
    _btn(s, "Ghost.TButton", C["card"], C["link"], C["card"],
         C["row_hover"], C["row_hover"], C["row_selected"], C["card"], C["text_disabled"])
    _btn(s, "Danger.TButton", C["bad_solid"], "#FFFFFF", C["bad_solid"],
         "#C0261A", "#C0261A", "#A52015", "#F0A8A2", "#FFFFFF")
```

### 4.3 Cards (the 1 px border + lift technique)

`ttk.Frame` can't draw a 1 px border, so cards use nested `tk.Frame`s: outer frame in `border` color, inner frame in `card` color, with 1 px padding (and 2 px at the bottom for a subtle "lift" in place of a shadow).

```python
class Card(tk.Frame):
    """White card, 1px border, 1px lift. Put children in `card.body`.
    accent: optional semantic solid color for a 4px left strip (banners, port cards, troubleshooter)."""
    def __init__(self, parent, accent: str | None = None, pad: int = 20, bg: str | None = None):
        super().__init__(parent, bg=C["border"])
        inner = tk.Frame(self, bg=bg or C["card"])
        inner.pack(fill="both", expand=True, padx=1, pady=(1, 2))   # bottom 2px = lift
        if accent:
            tk.Frame(inner, bg=accent, width=4).pack(side="left", fill="y")
        self.body = tk.Frame(inner, bg=bg or C["card"])
        self.body.pack(fill="both", expand=True, padx=pad, pady=pad)
```

Rules: cards sit on `canvas` with `CARD_GAP` (16 px) between them via `grid(padx=8, pady=8)` inside a container with `padx=PAGE_PAD-8`. A card header = title (`h2`) on the left, optional help/ghost link on the right, optional muted subtitle below. Never nest a bordered card inside a bordered card; use `card_inset` tiles (1 px `border`) inside.

### 4.4 Pills and badges

```python
PILL = {
    "ok":      dict(glyph="●", fg=C["ok_fg"],   bg=C["ok_bg"],   border=C["ok_border"]),
    "warn":    dict(glyph="▲", fg=C["warn_fg"], bg=C["warn_bg"], border=C["warn_border"]),
    "bad":     dict(glyph="✕", fg=C["bad_fg"],  bg=C["bad_bg"],  border=C["bad_border"]),
    "info":    dict(glyph="ⓘ", fg=C["info_fg"], bg=C["info_bg"], border=C["info_border"]),
    "neutral": dict(glyph="",  fg=C["neutral_fg"], bg=C["neutral_bg"], border=C["neutral_border"]),
}

def pill(parent, text, kind="ok", glyph=True):
    t = PILL[kind]
    label = f"{t['glyph']}  {text}" if glyph and t["glyph"] else text
    return tk.Label(parent, text=label, bg=t["bg"], fg=t["fg"], font=F_SMALL_STRONG,
                    padx=10, pady=2, bd=0, highlightthickness=1, highlightbackground=t["border"])

def new_badge(parent):
    return tk.Label(parent, text="NEW", bg=C["primary"], fg="#FFFFFF", font=F_SMALL_STRONG, padx=6, pady=1)
```

### 4.5 Sidebar & shell layout

```
┌─────────────┬──────────────────────────────────────────────────────────┐
│  ● BLIP     │  Top scan bar (white, 64px, 1px bottom border)           │
│             │  [Scan network]  ▓▓▓▓▓░░░░ 112 / 254 hosts  [Cancel]  [?]│
│  Dashboard  ├──────────────────────────────────────────────────────────┤
│  Devices    │  Alert banner (dismissible, optional)                    │
│  Ping Test  ├──────────────────────────────────────────────────────────┤
│  Reports    │                                                          │
│  Security   │   Page title (h1) + muted subtitle                       │
│             │   Cards on canvas background (#F4F6FB)                   │
│  ───────    │                                                          │
│  Local only │                                                          │
└─────────────┴──────────────────────────────────────────────────────────┘
```

- **Sidebar:** width 232 px, `sidebar_bg`. Logo block at top: `●` in `sidebar_accent` + "BLIP" 20 pt semibold white, 24 px padding. Nav items 44 px tall, 16 px horizontal padding, label `body_strong` in `sidebar_text`. Build as `tk.Frame` + `tk.Label` (not ttk) so hover/active can be bound with `<Enter>/<Leave>`.
  - Hover: `sidebar_hover`.
  - Active: `sidebar_active` fill, `#FFFFFF` text, 3 px `sidebar_accent` bar on the left edge.
  - Optional icons: Segoe Fluent Icons / Segoe MDL2 Assets glyphs in the same font family (Win 11 built-in, **no image packs**): Dashboard `\uE80F`, Devices `\uE772`, Ping Test `\uE9D9`, Reports `\uE9F9`, Security `\uEA18`. If a glyph doesn't render, drop icons rather than shipping images.
  - Footer: `sidebar_text_dim` 9 pt: "Everything stays on this PC." + app version. Separated by a `sidebar_divider` line.
- **Top scan bar:** `card` bg, height 64, 1 px `border` bottom line (a 1 px `tk.Frame`), horizontal padding 32.
  - **Scan network** = Primary. While scanning it becomes disabled (`Scanning…`).
  - **Progress:** styled `ttk.Progressbar` (§4.7), 240 px wide, 8 px tall; label `112 / 254 hosts` in `small` `text_muted`, right of the bar. Idle state hides the bar and shows `Last scan: Today, 3:42 PM` in `small`.
  - **Cancel** = Secondary, visible only while scanning.
  - Right-aligned: Ghost button `?  What do these numbers mean?`.
- **Content area:** `canvas` bg, `PAGE_PAD` 32 px. Page header = `h1` + muted one-line subtitle, 24 px below.

### 4.6 Alert banner (high latency / packet loss)

A full-width `Card` with a semantic `accent` strip and tinted background:

| Severity | Card bg | Accent strip | Text | Glyph |
|---|---|---|---|---|
| Warning (slow / some loss) | `warn_bg` | `warn_solid` | title `warn_fg`, body `text_secondary` | `▲` |
| Critical (unreachable / heavy loss) | `bad_bg` | `bad_solid` | title `bad_fg`, body `text_secondary` | `✕` |

Layout (single row, padding 16 × 12): glyph · **title** (`body_strong`) + one-sentence message (`body`) · ghost `View details` · dismiss `✕` (ghost, 28×28, `text_muted`, tooltip "Dismiss"). Dismiss hides it for the session; it reappears only if a **new** event occurs. Max one banner visible at a time (show the most severe).

### 4.7 Inputs, progress, scrollbar, Treeview

```python
def _inputs(s):
    s.configure("TEntry", fieldbackground=C["card"], foreground=C["text"], bordercolor=C["border_strong"],
                lightcolor=C["border_strong"], darkcolor=C["border_strong"], padding=(10, 8))
    s.map("TEntry", bordercolor=[("focus", C["primary"])], lightcolor=[("focus", C["primary"])],
          darkcolor=[("focus", C["primary"])])
    s.configure("TCheckbutton", background=C["card"], foreground=C["text"], font=F_BODY, focuscolor=C["card"])
    s.map("TCheckbutton", background=[("active", C["card"])], foreground=[("disabled", C["text_disabled"])])

def _progress(s):
    s.configure("Blip.Horizontal.TProgressbar", troughcolor=C["track"], background=C["primary"],
                bordercolor=C["track"], lightcolor=C["primary"], darkcolor=C["primary"], thickness=8)

def _scrollbar(s):   # slim, arrowless
    s.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    s.configure("Vertical.TScrollbar", background=C["border_strong"], troughcolor=C["canvas"],
                bordercolor=C["canvas"], lightcolor=C["border_strong"], darkcolor=C["border_strong"], width=10)
    s.map("Vertical.TScrollbar", background=[("active", C["text_disabled"])])

def _treeview(s):
    s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])      # remove outer border
    s.configure("Treeview", background=C["card"], fieldbackground=C["card"], foreground=C["text"],
                font=F_BODY, rowheight=44, borderwidth=0, relief="flat")
    s.map("Treeview", background=[("selected", C["row_selected"])], foreground=[("selected", C["text"])])
    s.configure("Treeview.Heading", background=C["card_inset"], foreground=C["text_muted"], font=F_SMALL_STRONG,
                relief="flat", borderwidth=0, padding=(16, 10), bordercolor=C["border"],
                lightcolor=C["card_inset"], darkcolor=C["card_inset"])
    s.map("Treeview.Heading", background=[("active", C["row_hover"])])
```

Treeview tags: `tree.tag_configure("odd", background=C["row_alt"])`. Use `Treeview` for **secondary and sortable tables** (scan history, raw port list). Because a `Treeview` cannot render per-cell pills or per-cell colors, the **Devices table must use the row-frame table pattern** below.

### 4.8 Devices table pattern (row frames with real pills)

One `tk.Frame` per device row inside a scrollable canvas (50–100 devices is fine); all rows share a `grid` column config so columns align:

- Row: `card` bg (`row_alt` on odd), height 44, 1 px `divider` frame under it, hover → `row_hover`.
- Cell content: Nickname (`body_strong`, double-click or ✎ glyph to rename) + `new_badge` if new; Hostname (`body`, `text_secondary`); Role pill (neutral/info); IP, MAC (`body`, `text_secondary`); Avg / Max latency (`body`, right-aligned, `42 ms`); Packet loss (`body`, right-aligned, `0%`); Status pill (`ok`/`warn`/`bad`).
- Values that are themselves problems get semantic `fg` color + `body_strong` (e.g. Max latency ≥ warning threshold → `warn_fg`; Packet loss > 0 → `warn_fg`; ≥ 10% → `bad_fg`). Healthy values stay `text_secondary`.
- Unreachable rows: all text switches to `text_muted`, latency cells show `—`, status pill `✕ Unreachable`.
- Header row: `card_inset`, 36 px, click to sort with `▲`/`▼` glyph after the label.
- Column header tooltips explain terms in plain English (see §8).

### 4.9 Help modal ("? What do these numbers mean?")

```python
def open_help_modal(parent):
    win = tk.Toplevel(parent, bg=C["border"])           # 1px border trick
    win.title("What do these numbers mean?")
    win.transient(parent); win.resizable(False, False)
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - 560) // 2
    y = parent.winfo_rooty() + 80
    win.geometry(f"560x520+{x}+{y}")  # or f"+{x}+{y}" after setting frame width
    win.grab_set(); win.bind("<Escape>", lambda e: win.destroy())
    inner = tk.Frame(win, bg=C["card"]); inner.pack(fill="both", expand=True, padx=1, pady=1)
    # ... header, definition list, footer button per spec below
```

Layout: 24 px padding. Header: `h2` "What do these numbers mean?" + muted one-liner "Plain-English meanings for everything on screen." Body: definition list with `h3` term + `body` `text_secondary` explanation (max 2 lines), each separated by a `divider`. Terms: **Network Health Score, Latency (Avg / Max), Packet Loss, Status (Healthy / Slow / Unreachable), Activity Readiness, Open Port / Risk level**. Each term includes a **"What's good?"** line with an example range in a `neutral` pill (for example `Good: under 50 ms`). Footer: right-aligned Primary `Got it`. Closes on Esc, on `Got it`, or on the window close button. Focus lands on `Got it`.

### 4.10 Tooltips

`tk.Toplevel(overrideredirect=True)`, bg `sidebar_bg`, fg `#FFFFFF`, 9 pt, padding 8×6, 400 ms delay, max width 280 px. Used for column headers, truncated values, and icon-only buttons.

---

## 5. Key Component Specs

### 5.1 Network Health Score hero card

```
┌────────────────────────────────────────────────────────┐
│ Network Health                            ? help       │
│ How your network is doing right now                    │
│                                                        │
│      ╭───────╮     ● Good                              │
│     │   82    │    Your network is working well.       │
│     │ out of  │    Everything responds quickly; one    │
│      ╰──100───╯    device is a little slow.             │
│                    ┌ Devices ─┐ ┌ Avg ────┐ ┌ Loss ──┐ │
│                    │   14     │ │ 28 ms   │ │ 0.4 %  │ │
│                    └──────────┘ └─────────┘ └────────┘ │
└────────────────────────────────────────────────────────┘
```

- Standard `Card`, ~40 % of the Dashboard row width, min width 420 px.
- **Ring (`tk.Canvas`, bg `card`, `highlightthickness=0`):** 176 px square, stroke 14 px, track `track`, value arc colored by score band (§2.2), arc starts at 12 o'clock and runs clockwise. Center: score in `display` 40 pt, `out of 100` in `small` `text_muted`.
- Right of ring: status pill (`●` Excellent / Good, `▲` Fair, `✕` Needs attention), one-sentence plain-English summary (`body`, ≤ 2 lines), then a row of 3 `Metric tiles`.
- **Metric tile:** `card_inset` bg, 1 px `border` (nested frame), padding 12 × 10, value `metric` 22 pt + unit `small` muted, label `small` muted underneath.

```python
def draw_score_ring(cv: tk.Canvas, score: int, size=176, thick=14):
    cv.delete("all")
    pad = thick // 2 + 2
    box = (pad, pad, size - pad, size - pad)
    color = C["ok_solid"] if score >= 70 else C["warn_solid"] if score >= 50 else C["bad_solid"]
    cv.create_oval(*box, outline=C["track"], width=thick)
    cv.create_arc(*box, start=90, extent=-359.9 * score / 100, style="arc", outline=color, width=thick)
    cv.create_text(size / 2, size / 2 - 8, text=str(score), font=F_DISPLAY, fill=C["text"])
    cv.create_text(size / 2, size / 2 + 28, text="out of 100", font=F_SMALL, fill=C["text_muted"])
```

Empty (no scan yet): ring is all `track`, center shows `—`, summary reads "Run a scan to see your score."

### 5.2 Activity Readiness badges

Four tiles in a 2 × 2 grid (or 4 × 1 when width > 1100 px) inside a single card titled **"What can your network handle?"**.

```
┌──────────────────────┐
│ Video Calls          │   label: h3
│ ● Ready              │   status pill
│ Smooth for HD calls. │   one-line reason: small, text_muted
└──────────────────────┘
```

- Tile: `card_inset` bg, 1 px `border`, padding 16, left accent strip not used (pill carries the color).
- Pill states: **Ready** (`ok`), **Limited** (`warn`), **Not ready** (`bad`).
- Reason line is plain English and specific: "Calls may freeze now and then." / "Pages load quickly."
- Activities, in fixed order: **Video Calls, Online Gaming, HD Streaming, Web Browsing**.
- Suggested default thresholds (**defaults only; keep the app's existing scoring logic if it exists**): Video Calls Ready ≤ 100 ms avg & ≤ 1 % loss · Online Gaming Ready ≤ 50 ms avg & ≤ 1 % loss · HD Streaming Ready ≤ 150 ms & ≤ 2 % loss · Web Browsing Ready ≤ 250 ms & ≤ 5 % loss; one tier worse = Limited; two tiers worse = Not ready.

### 5.3 "Wi-Fi vs. Router vs. ISP" 3-Hop Troubleshooter card

Full-width card titled **"Is it your Wi-Fi, your router, or your internet provider?"** with a primary button **`Check my connection`** in the header (Secondary, `Check again`, after the first run).

**Stepper (top half):** three nodes connected by two lines, horizontally centered, drawn on one `tk.Canvas` (height ~120 px, bg `card`):

```
  (✓)━━━━━━━━━━━━(✓)━ ━ ━ ━ ━ ━ ━(✕)
 Your Wi-Fi       Your router      Internet (ISP)
  4 ms             9 ms             Not responding
```

- Node: 36 px circle, filled with the state's `bg`, 2 px outline in the state's `solid`, glyph (`✓` ok, `▲` warn, `✕` bad, `…` while testing, `–` not tested) in the state `fg` 14 pt semibold.
- Connector: 3 px line; solid in `ok_solid` when both ends pass; dashed (`dash=(6, 4)`) `bad_solid` when the downstream node fails; `border_strong` when untested.
- Under each node: name (`h3`), result line (`body`, `text_secondary`: `4 ms` or `Not responding`), center-aligned. The **first failing hop** gets a small `info` pill: `Likely the problem`.
- While testing, nodes animate through `…` sequentially (≤ 600 ms per node). No spinners.

**Diagnosis panel (bottom half):** nested `card_inset` frame with a 4 px left accent strip in the diagnosis color.

- Headline (`h3`), plain English: "Your router is fine, but your internet provider isn't responding."
- Short explanation (`body`, ≤ 2 sentences).
- **"What to try"**: numbered list of ≤ 4 steps (`body`), each starting with a verb: "1. Unplug your router for 30 seconds, then plug it back in."
- Footer (`small`, `text_muted`): "Tested just now · 3:42 PM".
- All-good diagnosis uses `ok` accent: "All three links look healthy. If a site is slow, the problem is likely that site."

### 5.4 Risk-ranked open-port cards (Security page)

Sort order: **High → Medium → Info**. A summary strip above the list: `✕ 2 High  ▲ 1 Medium  ⓘ 4 Info` using pills.

```
┌┃────────────────────────────────────────────────────────┐
│┃ 23   Telnet                              ✕ High risk    │
│┃ On: Main Router (192.168.1.1)                           │
│┃                                                         │
│┃ What this means                                         │
│┃ Anyone on your network can try to log in to this        │
│┃ device, and the connection isn't private.               │
│┃                                                         │
│┃ How to fix it                                           │
│┃ Turn off Telnet in the router's settings.               │
└┃────────────────────────────────────────────────────────┘
```

- `Card` with `accent` = risk `solid` (High `bad_solid`, Medium `warn_solid`, Info `info_solid`). Gap between cards 12 px.
- Header row: port number in `metric` 22 pt + service name `h3`; risk pill right-aligned (`✕ High risk`, `▲ Medium risk`, `ⓘ Info`).
- Sub-line: `small` `text_muted`: `On: <nickname> (<ip>)`.
- Two labeled blocks: **What this means** and **How to fix it**: labels in `small_strong` `text_muted`, text in `body` `text_secondary`, wrap 560 px.
- **Info cards** use the same structure with padding 16 (not 20). Their "How to fix it" can read "Nothing to do unless you don't recognize this device."
- Fix step is always one sentence, imperative, and doable by a non-expert.

### 5.5 Top 3 Priority Actions card (Reports page)

```
┌─────────────────────────────────────────────────────────┐
│ Top 3 things to do                                      │
│ ─────────────────────────────────────────────────────── │
│ (1)  Turn off Telnet on your router        ⏱ 2 min  [ ] │
│      It lets anyone on your network try to log in.      │
│ ─────────────────────────────────────────────────────── │
│ (2)  Move the TV closer to the router      ⏱ 5 min  [ ] │
│      It's responding slowly (210 ms).                   │
│ ─────────────────────────────────────────────────────── │
│ (3)  Restart your router                   ⏱ 1 min  [ ] │
│      A restart clears most slow-downs.                  │
└─────────────────────────────────────────────────────────┘
```

- Rows separated by 1 px `divider`; row padding 16 vertical.
- **Number badge:** 28 px circle (`tk.Canvas`), `primary_soft` fill, `link`-colored number. When checked → `ok_bg` fill with `ok_fg` `✓`.
- Title `body_strong`, reason `small` `text_muted`, effort chip `neutral` pill (`About 2 min`), checkbox (`ttk.Checkbutton`, style `TCheckbutton`) on the far right.
- Checked: title gets overstrike font, color `text_muted`; state is session-only.
- Order by impact (highest risk first). Always exactly 3 (fewer if fewer exist; if zero, show the success state in §8).

### 5.6 Executive summary banner (Reports page top)

`Card` with a semantic accent strip (overall status), padding 24. Left: `h2` headline sentence ("Your network is in good shape."), `body` one-liner. Right/below: three inline stats separated by `divider` lines (**Devices found**, **Slow devices**, **Risks found**) as `metric` numbers over `small` labels, plus `small` timestamp. Directly beneath: button row, left-aligned, gap 8 px: **Export PDF** (Primary) · **Export HTML** (Secondary) · **Copy Summary** (Secondary). After Copy Summary succeeds, the label changes to `✓ Copied` for 2 seconds, then reverts.

### 5.7 Live Watch (Ping Test) page

Top control strip (card): target entry + `Start` (Primary) / `Stop` (Secondary). Under it, a card with the Matplotlib chart (§6). Under the chart (or beside it at wide widths): 3 Metric tiles **Avg**, **Max**, **Loss**. Tile value colors: normal `text`; crossing warning threshold → `warn_fg`; heavy loss → `bad_fg`. A `small` caption under the chart: "Showing the last 30 checks."

---

## 6. Matplotlib Chart Theme Spec

Use the object-oriented API with `matplotlib.figure.Figure` (never `pyplot` in Tk). Set rc fonts once at startup. **Reuse the figure and update line data** (`line.set_data(...)`, `canvas.draw_idle()`) in Live Watch rather than rebuilding it every tick.

```python
import numpy as np
import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from blip.ui.theme import C

mpl.rcParams["font.family"]      = "sans-serif"
mpl.rcParams["font.sans-serif"]  = ["Segoe UI", "Arial", "DejaVu Sans"]
mpl.rcParams["axes.unicode_minus"] = False

WARN_LATENCY_MS = 100   # use the app's existing "Slow" threshold if one exists

def style_axes(ax):
    ax.set_facecolor(C["card"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(C["border_strong"])
    ax.spines["bottom"].set_linewidth(1.0)
    ax.grid(axis="y", linestyle=(0, (4, 4)), linewidth=0.8, color=C["border"])
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", colors=C["text_muted"], labelsize=9, length=0, pad=8)
    ax.margins(x=0.01)

def make_figure(width_in=7.2, height_in=3.0, dpi=100):
    fig = Figure(figsize=(width_in, height_in), dpi=dpi, facecolor=C["card"])
    ax = fig.add_subplot(111)
    style_axes(ax)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.92, bottom=0.14)
    return fig, ax

def plot_latency(ax, samples):          # samples: list[float | None], most recent last, max 30
    ax.clear(); style_axes(ax)
    y = np.array([np.nan if v is None else v for v in samples], dtype=float)
    x = np.arange(len(y))
    ax.fill_between(x, y, 0, color=C["primary"], alpha=0.08, linewidth=0)
    ax.plot(x, y, color=C["primary"], linewidth=2.2, solid_capstyle="round")
    last = np.where(~np.isnan(y))[0]
    if last.size:                       # highlight the newest reading
        ax.plot(x[last[-1]], y[last[-1]], "o", markersize=7, markerfacecolor=C["card"],
                markeredgecolor=C["primary"], markeredgewidth=2)
    lost = np.where(np.isnan(y))[0]     # lost pings → small red ticks on the baseline
    ax.plot(lost, np.zeros_like(lost), marker="x", linestyle="none", color=C["bad_solid"], markersize=6, markeredgewidth=1.6)
    ax.axhline(WARN_LATENCY_MS, color=C["warn_solid"], linewidth=1.2, linestyle=(0, (5, 4)))
    ax.text(0.995, WARN_LATENCY_MS, " Slow above 100 ms", transform=ax.get_yaxis_transform(),
            ha="right", va="bottom", fontsize=9, color=C["warn_fg"])
    ax.set_ylim(0, max(150, np.nanmax(y) * 1.25 if np.isfinite(y).any() else 150))
    ax.set_xlim(0, 29)
    ax.set_ylabel("")                   # units live in the tiles/caption, not axis titles
    from matplotlib.ticker import FuncFormatter
    ax.yaxis.set_major_formatter(FuncFormatter(lambda val, _: f"{int(val)} ms"))
```

| Property | Value |
|---|---|
| Figure / axes background | `card` `#FFFFFF` (never transparent) |
| Spines | Top/right/left **removed**; bottom 1 px `border_strong` |
| Gridlines | **Horizontal only**, dashed `(4, 4)`, 0.8 pt, `border` `#E3E7F1` |
| Primary series | `primary` `#3B5BFF`, 2.2 pt, round caps; 8 % area fill; newest point = white-filled circle with blue 2 pt ring |
| Secondary / comparison series | `chart_secondary` `#9AA6C6`, 1.8 pt (e.g., previous scan) |
| Warning threshold | Dashed 1.2 pt line in `warn_solid` + text label in `warn_fg`, right-aligned |
| Lost packets | `bad_solid` × markers on the baseline (never break the line with garbage values; gaps use NaN) |
| Fonts | Segoe UI (fallback Arial); tick labels 9 pt `text_muted`; annotations 9 pt; **no chart title inside the figure** (the card header is the title); no legend unless ≥ 2 series (then top-right, no frame, 9 pt) |
| Axes | y starts at 0; x = last 30 samples, ticks every 10 (`30s ago`, `20s ago`, `10s ago`, `Now`); no tick marks (`length=0`) |
| Size | Live Watch: 7.2 × 3.0 in @ 100 dpi; Dashboard trend: 7.2 × 2.2 in; Report export: same theme at 200 dpi |
| Dashboard trend (score over scans) | Same style; y fixed 0–100; color `primary`; points `o` 5 px; optional light band shading: 70–100 `ok_bg`, 0–49 `bad_bg` at alpha 0.5 |

Embedding: `canvas = FigureCanvasTkAgg(fig, master=card.body); canvas.get_tk_widget().configure(bg=C["card"], highlightthickness=0)`.
**Exporting for reports:** `fig.savefig(buf, format="png", dpi=200, facecolor=C["card"])`. Charts in HTML are embedded as base64 PNG; in PDF via `pdf.image(...)`.

---

## 7. HTML & `fpdf2` PDF Parity Rules

**Principle:** exported reports are an extension of the desktop app. Same palette, same status words, same glyphs, same card-on-canvas layering, same plain-English copy. Reports must be **fully offline** (no CDN fonts/scripts) and **print-friendly**.

### 7.1 Token → surface mapping

| Token | Tkinter | Matplotlib | HTML (CSS var) | PDF RGB (`fpdf2`) |
|---|---|---|---|---|
| `canvas` | `C["canvas"]` | n/a | `--canvas: #F4F6FB` | (244, 246, 251) |
| `card` | `C["card"]` | facecolor | `--card: #FFFFFF` | (255, 255, 255) |
| `card_inset` | `C["card_inset"]` | n/a | `--inset: #F8F9FD` | (248, 249, 253) |
| `border` | `C["border"]` | grid | `--border: #E3E7F1` | (227, 231, 241) |
| `border_strong` | `C["border_strong"]` | baseline | `--border-strong: #CBD2E3` | (203, 210, 227) |
| `text` | `C["text"]` | n/a | `--text: #111A33` | (17, 26, 51) |
| `text_secondary` | `C["text_secondary"]` | n/a | `--text-2: #4A5573` | (74, 85, 115) |
| `text_muted` | `C["text_muted"]` | ticks | `--muted: #5F6B8A` | (95, 107, 138) |
| `primary` | `C["primary"]` | line | `--primary: #3B5BFF` | (59, 91, 255) |
| `sidebar_bg` (report header) | `C["sidebar_bg"]` | n/a | `--navy: #0F1B3D` | (15, 27, 61) |
| `ok_fg / bg / border / solid` | tokens | `ok_solid` | `#0F7A4A / #E3F6EC / #BFE6D2 / #16A36A` | (15,122,74) / (227,246,236) / (191,230,210) / (22,163,106) |
| `warn_fg / bg / border / solid` | tokens | `warn_solid` | `#8A5A00 / #FFF3D6 / #F5DDA0 / #C77700` | (138,90,0) / (255,243,214) / (245,221,160) / (199,119,0) |
| `bad_fg / bg / border / solid` | tokens | `bad_solid` | `#B42318 / #FDE8E6 / #F7C1BB / #D92D20` | (180,35,24) / (253,232,230) / (247,193,187) / (217,45,32) |
| `info_fg / bg / border / solid` | tokens | n/a | `#2F4BE0 / #E8EDFF / #C7D2FF / #3B5BFF` | (47,75,224) / (232,237,255) / (199,210,255) / (59,91,255) |
| `neutral_fg / bg / border` | tokens | n/a | `#4A5573 / #EEF1F8 / #DCE1EE` | (74,85,115) / (238,241,248) / (220,225,238) |

### 7.2 Jinja2 HTML report rules

- One self-contained `.html` file; **inline `<style>`**, no external assets; chart images as base64 `data:` URIs.
- Font stack: `"Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif`. Base 15 px / line-height 1.55. Max content width 880 px centered; `canvas` page background; cards white with `1px solid var(--border)` and `border-radius: 10px` (radius is allowed in HTML/PDF; keep small and consistent). No box-shadows (print).
- Header band in `--navy` with white "BLIP Network Report" (h1 22 px semibold), subtitle in `#C9D3F0`, timestamp in `#8E9BC4`.
- Section order mirrors the app: **Executive summary → Top 3 Priority Actions → Network Health (score + readiness) → Devices table → Security (risk-ranked ports) → Glossary ("What do these numbers mean?")**.
- Pills: `display:inline-block; padding:2px 10px; border-radius:999px; font:600 12px; border:1px solid <border>; background:<bg>; color:<fg>` with the **same glyph + word** as the app (`● Healthy`, `▲ Slow`, `✕ Unreachable`, `NEW` solid blue).
- Port cards: 4 px left border in the risk `solid`, "What this means" / "How to fix it" labels exactly as in the app.
- Table: header row `--inset` background, 12 px muted header text, 44 px-equivalent rows (`padding: 12px 14px`), `border-bottom: 1px solid var(--divider)`, numeric columns right-aligned.
- Add `@media print` rules: `body{background:#fff}`, cards `break-inside:avoid`, header keeps navy with `-webkit-print-color-adjust: exact; print-color-adjust: exact;`, hide nothing that carries meaning. A4 page, `@page { margin: 16mm; }`.

```css
:root {
  --navy:#0F1B3D; --canvas:#F4F6FB; --card:#FFFFFF; --inset:#F8F9FD;
  --border:#E3E7F1; --border-strong:#CBD2E3; --divider:#EDF0F7;
  --text:#111A33; --text-2:#4A5573; --muted:#5F6B8A;
  --primary:#3B5BFF; --link:#2F4BE0;
  --ok-fg:#0F7A4A;   --ok-bg:#E3F6EC;   --ok-bd:#BFE6D2;   --ok:#16A36A;
  --warn-fg:#8A5A00; --warn-bg:#FFF3D6; --warn-bd:#F5DDA0; --warn:#C77700;
  --bad-fg:#B42318;  --bad-bg:#FDE8E6;  --bad-bd:#F7C1BB;  --bad:#D92D20;
  --info-fg:#2F4BE0; --info-bg:#E8EDFF; --info-bd:#C7D2FF; --info:#3B5BFF;
  --neutral-fg:#4A5573; --neutral-bg:#EEF1F8; --neutral-bd:#DCE1EE;
}
```

### 7.3 `fpdf2` PDF rules

- **Page:** A4 portrait, margins 18 mm, auto page break at 18 mm. Page background stays white (do not paint the whole page `canvas`; paint `canvas` only behind the header area if desired).
- **Colors:** always from `RGB[...]` (generated from `theme.py`): `pdf.set_fill_color(*RGB["ok_bg"])`, `pdf.set_draw_color(*RGB["border"])`, `pdf.set_text_color(*RGB["text"])`.
- **Fonts:** try to register Segoe UI from `C:\Windows\Fonts\segoeui.ttf` / `segoeuib.ttf` (or `seguisb.ttf`) with `pdf.add_font` (local use only; do not bundle the font file in the repo). If unavailable, fall back to built-in **Helvetica**. With core fonts only Latin-1 is available, so **do not rely on `● ▲ ✕ ⓘ ✓` glyphs in the PDF**; draw them as shapes (see below) or show the word only.
- **Sizes (pt):** report title 20 (white on navy header), h2 14, h3 11, body 10, caption/table header 8.5, pill 8.5. Line height ≈ 1.4× font size.
- **Header band:** full-width navy rectangle, 28 mm tall, white title + `#C9D3F0` subtitle.
- **Cards:** `pdf.rect(x, y, w, h, style="DF")` with fill `RGB["card"]`, draw `RGB["border"]`, 0.2 mm line; if your installed `fpdf2` supports `round_corners=True`, use `corner_radius=1.5` (mm). Left accent strip for port cards and summary: 1.2 mm wide filled rect in the semantic `solid`.
- **Pills:** measure text with `pdf.get_string_width`, draw rounded rect (fill semantic `bg`, draw semantic `border`, text semantic `fg`), 5.2 mm tall, 3 mm horizontal padding. Status dot/glyph: `pdf.ellipse(x, y, 1.8, 1.8, style="F")` in the semantic `solid` for `●`, small filled triangle via `pdf.polygon` for `▲`, two crossed `pdf.line`s for `✕`.
- **Tables:** header row fill `RGB["card_inset"]`, 8.5 pt `RGB["text_muted"]`; rows 8 mm tall; 0.2 mm `RGB["divider"]` line under each row; numeric columns right-aligned; no vertical rules. Column order identical to the app.
- **Charts:** include the Matplotlib PNG exported at 200 dpi (same theme), width = content width, with a caption (`caption` style) beneath.
- **Footer:** `RGB["text_muted"]` 8.5 pt: `Created by BLIP · <date/time> · Page X of Y`.
- **Helper skeleton:**

```python
from fpdf import FPDF
from blip.ui.theme import RGB

def pdf_pill(pdf: FPDF, x, y, text, kind):      # kind: ok / warn / bad / info / neutral
    fg, bg, bd = RGB[f"{kind}_fg"], RGB[f"{kind}_bg"], RGB[f"{kind}_border"]
    pdf.set_font_size(8.5)
    w = pdf.get_string_width(text) + 6 + (4 if kind != "neutral" else 0)   # room for status dot
    pdf.set_fill_color(*bg); pdf.set_draw_color(*bd); pdf.set_line_width(0.2)
    pdf.rect(x, y, w, 5.2, style="DF")           # add round_corners=True, corner_radius=2.6 if supported
    if kind != "neutral":
        pdf.set_fill_color(*RGB[f"{kind}_solid"]); pdf.ellipse(x + 2.2, y + 1.7, 1.8, 1.8, style="F")
    pdf.set_text_color(*fg); pdf.set_xy(x + (6 if kind != "neutral" else 3), y + 0.4)
    pdf.cell(w - 6, 4.4, text)
    return w
```

### 7.4 Parity checklist (must hold for every export)

1. Same status words and glyph/dot color meaning as the app (Healthy / Slow / Unreachable; Ready / Limited / Not ready; High / Medium / Info).
2. Same section order and the same plain-English strings as the GUI (single source of copy, see §8).
3. Same hex/RGB values, derived from `theme.py`, never retyped.
4. Readable in black-and-white print (words and glyphs carry meaning, not just color).
5. Same number formatting: `42 ms`, `0.4%`, `—` for missing.

---

## 8. Plain-English Microcopy & Empty/Error State Rules

Keep all user-facing strings in one module (`blip/gui/copy.py`) so GUI, HTML, and PDF use identical wording.

### 8.1 Voice

- Calm, friendly, direct. Write for a homeowner or student: short sentences, everyday words.
- **Sentence case** for buttons, titles, and labels (`Scan network`, not `SCAN NETWORK`). Buttons start with a verb: `Scan network`, `Cancel`, `Export PDF`, `Copy summary`, `Check my connection`, `Got it`.
- Never blame the user. Never use "failed", "error code", "fatal", "invalid" in headlines. Never show raw exceptions or stack traces in the UI (log them; offer "Copy details" as a Ghost button).
- One idea per sentence. ≤ 2 sentences per message. Always put the next step in the message.
- Prefer "your router" over "gateway", "response time" explanations over "RTT", "internet provider" over "ISP" (use `Internet (ISP)` in the stepper label since the user's brief requires it).
- Units: `42 ms`, `0%`, `14 devices`. Singular/plural correct (`1 device`).
- No exclamation marks except the success state "All clear!" no more than once per screen. No emoji in the app.

### 8.2 Required technical labels (keep) and their plain-English help

| Label shown in UI | Tooltip / help-modal meaning |
|---|---|
| Avg Latency | "How long a device usually takes to answer. Lower is better." Good: under 50 ms |
| Max Latency | "The slowest answer during the test. Big jumps can cause stutters." |
| Packet Loss | "How many messages never got an answer. Even 1–2% can make calls glitchy." Good: 0% |
| Status: Healthy / Slow / Unreachable | "Responding normally / Responding slowly / Not responding" |
| Network Health Score | "One number (0–100) that sums up how your network is doing." |
| Open port | "A door on a device that is accepting connections. Some doors should stay closed." |

### 8.3 Status & risk wording

| State | Pill text | One-line meaning |
|---|---|---|
| Healthy | `● Healthy` | Responding normally. |
| Slow | `▲ Slow` | Responding slowly. |
| Unreachable | `✕ Unreachable` | Not responding. |
| Ready / Limited / Not ready | `● Ready` / `▲ Limited` / `✕ Not ready` | Short, specific to the activity. |
| High / Medium / Info | `✕ High risk` / `▲ Medium risk` / `ⓘ Info` | Fix soon / Worth fixing / Good to know. |
| New device | `NEW` | "First time we've seen this device." |

### 8.4 Empty states

Centered inside the card: 56 px circle (`primary_soft` fill, glyph in `link`), `h3` title, `body` `text_muted` one-liner (max 360 px wide), then **one** Primary action.

| Situation | Title | Message | Action |
|---|---|---|---|
| No scan yet (Dashboard) | Let's check your network | Run a quick scan to see your score and what's connected. | `Scan network` |
| No devices yet (Devices) | No devices to show yet | Scan your network and everything connected will appear here. | `Scan network` |
| Scan running, nothing found yet | Looking for devices… | This usually takes under a minute. | *(none; Cancel is in the top bar)* |
| Ping test not started | Ready when you are | Pick a device and press Start to watch its response time live. | `Start` |
| No security results | No security check yet | Run a security check to see which doors are open on your devices. | `Check security` |
| No report yet | Nothing to export yet | Run a scan first, then you can save or share a report. | `Scan network` |
| Security: nothing risky | All clear! | We didn't find any risky open doors on the devices we checked. | *(none)* |
| Top 3 actions: nothing to do | You're all set | Nothing needs your attention right now. | *(none)* |

### 8.5 Error & warning states

Pattern: **What happened → Why it might be → What to do.** Use an alert banner (§4.6) for app-wide problems, an inline `bad_fg`/`warn_fg` message for field-level problems, and a modal only when the user must decide something. Always offer a way forward; use Ghost `Copy details` for technical info.

| Situation | Message |
|---|---|
| No internet / not on a network | "You don't seem to be connected to a network. Check your Wi-Fi or cable, then try again." (`Try again`) |
| Scan cancelled | "Scan stopped. We found 38 of 254 addresses before you cancelled." (`Scan again`) |
| Scan partially done / timeouts | "Some devices didn't answer. They may be asleep or blocking requests." |
| Target unreachable (Ping Test) | "We can't reach 192.168.1.50. Check that it's turned on and on the same network." |
| High latency alert | "Your network is responding slowly. Average response time is 180 ms. Calls and games may lag." |
| Packet loss alert | "Some data isn't getting through (12% lost). Try restarting your router." |
| Needs permission | "Windows needs your OK to run this check. Choose Yes when asked." |
| Export failed | "We couldn't save the report. Pick a different folder and try again." (`Choose folder`) |
| Copy to clipboard OK | Button label turns to `✓ Copied` for 2 s |
| Unknown / unexpected | "Something went wrong on our side. Nothing was changed on your devices. Try again, or copy the details to share." |

### 8.6 Loading & progress

- Scan: `112 / 254 hosts` next to the bar (always numeric, never "Loading…" alone). On finish, show `Scan complete · 14 devices found` as a `small` `ok_fg` line for 5 seconds, then revert to `Last scan: …`.
- Never use blocking spinners; show skeleton rows in `track` color for table loads > 300 ms.
- Long operations (> 3 s) always show what is happening: `Checking your router…`, `Checking internet provider…`.

### 8.7 Final self-check for generated UI code

Before returning code, verify: (1) all colors come from `C`/`RGB`; (2) only one Primary button per view; (3) every status has color + glyph + word; (4) body text ≥ 10 pt, nothing < 9 pt; (5) spacing uses the §3.2 constants; (6) copy comes from `copy.py` and passes §8.1; (7) charts use `style_axes()`; (8) no external icon packs, no `CustomTkinter`, no shadows/gradients/RGBA in Tk.

## 9. Web UI Refinement Tokens & Visual Upgrades (`pywebview`)

### 9.1 Optional Dark Theme (Light Default + Toggle)
- Default theme on first launch is **Light** (using Section 2 tokens via CSS
  variables on `:root`).
- Clicking the sidebar theme toggle applies `[data-theme="dark"]` (persisted in
  `localStorage`) using the refined LabsAI navy palette:
  - `--canvas: #070D1D` (deep midnight navy)
  - `--sidebar-bg: #0A1329` | `--sidebar-active: #16244A`
  - `--card: #0F1A36` | `--card-inset: #152347`
  - `--border: #1E2E58` | `--divider: #19274C`
  - `--text: #F1F5FF` | `--text-secondary: #B9C4E2` | `--text-muted: #7F8DB5`
  - `--primary: #4F6BFF` | `--primary-soft: rgba(79, 107, 255, 0.16)`
  - Semantic status pills keep high-contrast translucent dark tints with bright
    accessible foregrounds (`#34D399` ok, `#FBBF24` warn, `#F87171` bad).

### 9.2 Required Visual & UX Components
1. **Greeting Header:** `"Here's your network review"` + subtitle + `Last scan` chip +
   primary `Download Report` (PDF/HTML) button + `?` Help modal trigger.
2. **5-Axis Radar Chart ("Network Health Summary"):** Pure inline SVG pentagon
   plotting **Speed**, **Stability**, **Packet Loss**, **Device Health**, and
   **Security** (0–100% per axis with colored `%` labels outside each vertex,
   concentric polygon gridlines, translucent blue polygon fill).
3. **Devices Table Latency Range Bars + Device Type Icons:**
   - Infer device type (`router`, `laptop`, `phone`, `tv`, `iot`, `unknown`) from
     `device_role`, `vendor`, and `hostname`; render crisp inline Lucide-style SVGs.
   - Replace plain latency cells with a compact horizontal **range bar**
     (healthy green zone vs. slow amber zone + vertical/dot position marker + `42 ms` label).
4. **Insights Card (Rule-Based Icon Rows):** Outlined circle semantic icons
   (green/amber/red) + concise plain-English takeaways (e.g., `"Your router is
   responding great (4 ms)"`, `"Living Room TV is responding slowly"`).
5. **Clickable Recommended Actions Rows:** Chevron `›` action rows (replacing
   plain checkboxes) that jump straight to the relevant Device, Troubleshooter,
   or Security fix detail on click.
6. **Score Trend Area Chart with Comparison Line:** Smooth SVG area chart with
   blue gradient fill comparing recent scans against either **Previous Scan** or a
   **"Typical Home Network" (80/100)** dashed benchmark line, paired with
   right-hand summary score tiles (`Your Score` vs `Benchmark`).
7. **Motion & Skeleton Shimmer:** Smooth CSS transitions (`180ms–450ms`), SVG
   score-ring fill + count-up number animation, gentle card fade-in, and CSS
   shimmer skeleton placeholders while scanning.