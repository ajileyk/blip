# BLIP macOS UI/UX Standard (`prompts/01b_macos_ui_standard.md`)

> **Usage:** Always pair this file with `#file:prompts/00_guardrails.md` and `#file:prompts/01_design_system.md`. This document overrides any earlier iOS touch-sized, verbose, or colorful card rules. Every page in `blip/gui/web/` must obey these rules strictly.

---

## 1. Visual Restraint & Color Discipline ("Less Colorful")
- **Mostly Neutral Grays + One Accent:** The entire interface uses quiet neutral surfaces (`#FFFFFF` cards on off-white canvas in Light; layered dark grays—never `#000000`—in Dark) with **macOS Blue (`#007AFF` / `#0A84FF`)** reserved for the primary action, active selection, focus rings, and primary chart lines (including the 5-axis Radar polygon and vertices—NO rainbow dots on radar vertices).
- **One Primary Button Per View:** Maximum ONE solid accent-blue button per screen. All other buttons (`Download PDF`, `Export HTML`, `Copy summary`, `Cancel`, `Mark as expected`, `Re-check port`, `?`) are neutral surface controls with `1px` hairline borders.
- **Restrained Pills & Bars:**
  - Counts, metadata, scan history scores, timestamps, and role tags use **quiet neutral gray** (no colorful capsules).
  - Green, amber, and red are reserved **strictly** for real health/severity status using low-saturation tints + a tiny `6px–8px` dot + readable text—never bright neon-green bars or shouting bright-red metric numbers (`152 ms` / `505 ms` stay primary text ink; small muted deltas carry change).
  - Healthy breakdown bars (`>= 75%`) use calm neutral slate or subtle single-accent blue; only `Fair` (`50–74%`) uses amber and `Poor` (`< 50%`) uses red.

## 2. Minimalism, Box Reduction & Zero Redundant Copy
- **No Boxes-Inside-Boxes:** Group related rows (breakdown factors, security findings, report details, activity readiness) inside **ONE** rounded white container separated by `1px` hairline dividers—never wrap every individual row in its own bordered card.
- **Outside Section Headers:** Use small (`11–12px`) semibold muted sentence-case headers cleanly outside/above grouped containers instead of noisy nested header bars.
- **No Duplicate Information:** Never show the same metric or finding twice on one screen (e.g., no pill in header + word beside ring; no score in both Score card and Trend card; no 3 Priority cards above the exact same 3 Security rows; no `● High` repeated on every row inside a `High` section).
- **Zero Unnecessary Copy:**
  - NO cliché eyebrows (`"BLIP update"`, `"NETWORK INTELLIGENCE"`), NO redundant subtitles under obvious titles, NO obvious instructions (`"Use the toolbar above to export..."`), and NO robotic meta text (`"click Re-check port below"`).
  - NO misleading `"Review findings"` pills, NO `"Waiting for scan"` once scanned, and NO `"Unknown"` device names (fall back: `nickname -> valid hostname -> vendor -> IP -> "Unnamed device"`).
  - Whole-number milliseconds (`242 ms`, `52 ms`) and accurate counts (`"3 of 4"`, `"1 device"`).

## 3. Pointer-First macOS Desktop Craft
- **Density:** Body `13px`, secondary/captions `11–12px`, compact `24–28px` controls (`6px` radius), cards/grouped lists `9px` radius, dialogs/sheets `12px` radius, `4px` spacing grid (`4, 8, 12, 16, 24, 32`), `tabular-nums` on every latency, loss, score, and timestamp.
- **Font Uniformity:** Single sans-serif family everywhere (`Inter` local if bundled, `Segoe UI Variable` / `Segoe UI` fallback). Do NOT switch dates, IPs, or `Network details` to clunky monospace blocks.
- **Cursors & Selection:** Normal **arrow cursor (`default`)** on buttons, `?`, and clickable rows; hand cursor (`pointer`) only on real text links. `user-select: none` on UI chrome; keep IPs, MACs, hostnames, and report text selectable.
- **Equal Edge Padding:** Top Toolbar (`20px`) and bottom Status Bar (`16px`) must have equal left and right padding so `Scan network`, `Export PDF`, `Check security`, and `Cancel` never clip or touch the window edge.
- **macOS Popups Only:** Zero bottom sheets. Use ONLY centered alert dialogs (confirm/error), top-attached slide-down sheets (Rename), and anchored outside-click popovers (`?` Score explanation), all with `Esc`/`Enter` + focus trap.

## 4. Unified Score Scale & Critical-Factor Cap
- **Single Scale Everywhere:** `90–100` **Excellent** (green) · `75–89` **Good** (green) · `50–74` **Fair** (amber) · `0–49` **Poor** (red).
- **Safety Cap:** If any of the 5 radar factors is critical (`< 50%`), the overall label cannot exceed **Fair** (amber), preventing `"Good"` from sitting next to `"Not ready"` activities.

## 5. Page-Specific Structural Contracts
- **Dashboard:** 2-card equal-height top row with aligned headers (`Network health`: score ring + 1 status word + delta chip + cause-naming verdict, 4-up `Devices / Avg / Max / Loss` strip with deltas, `Activity readiness` sorted worst-first with threshold reasons & `"X of 4"`; `Score breakdown`: larger single-accent 5-axis Radar + compact `?` popover + 1 grouped 5-factor list sorted weakest-first with real measurement lines & click routing). Trend chart + Insights + 1-click Troubleshooter sit cleanly below without repeating top-card stats.
- **Devices:** Full-width dense table (Search + segmented filter `All | Healthy | Slow | Unreachable | New`) + docked `300–340px` right-hand Inspector drawer (overlaying on narrow windows).
- **Ping Test / Live Watch:** Full-width `ResizeObserver` non-stretching live chart (showing more history when wider, hover readout, threshold line, status-colored points), Router preselected, `1s | 2s` segmented control, 4-cell `Avg / Max / Min / Loss` strip, inline one-off Ping table.
- **Reports:** Master-detail (`280–310px` calm `Scan history` list with mini trend sparkline on left; centered `~720px` paper document on right with logo, single quiet timestamp caption, clean ring with ONLY score + `/ 100` inside and status label beneath, `"Compared to previous scan"`, `Priority actions`, compact `Devices summary`, 2-col sans-serif `Network details`; toolbar exports + HUD toast).
- **Security:** `[Target ▾]` + `[Check security]` in toolbar; borderless segmented filter (`All · High · Medium · Info`) + device count; NO duplicate 3-card Priority row; minimal macOS grouped findings (`High`, `Medium`, `New devices`, collapsed `Expected` & `General recommendations`) + `340px` right Detail panel (`Mark as expected` / `Restore` + `Re-check port`).

## 6. Skeleton & Empty-State Standards
- **Skeletons ONLY During Active Loading/Scanning:** Never leave skeletons visible when idle, canceled, errored, or empty.
- **Exact Geometry Parity:** Skeleton blocks must mirror the exact height, columns, and card proportions of real content so switching from skeleton → real data causes **zero layout jump**.
- **Subtle Shimmer in Both Themes:** Use low-contrast theme variables (`var(--track)` to `var(--card-inset)`—never bright white flashes in Dark mode), `9px`/`6px` radii matching real components, `aria-hidden="true"`, and static muted opacity when `prefers-reduced-motion: reduce` is enabled.
- **Empty States:** When no scan exists yet, show clean centered empty states (e.g., `"Run a scan to see your report"` / `"Run a scan to check device security"`) with one `Scan network` action—never broken half-rendered skeletons.