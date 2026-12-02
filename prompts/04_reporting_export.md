# Task Prompt 3: Action Plan HTML/PDF Reports & Clipboard Support Summary

Inspect these exact files before editing:
- `blip/reporting/report_generator.py`
- `templates/report_template.html`
- `requirements.txt`

Follow `prompts/00_guardrails.md` and `prompts/01_design_system.md`.

1. **Update `templates/report_template.html` & `blip/reporting/report_generator.py`:**
   - Keep existing `report_generator.py` function entry points compatible while
     accepting optional `action_plan: dict | None = None` and
     `troubleshoot_result: dict | None = None` (computing via `analyzer.py` fallback
     if not supplied).
   - Render `templates/report_template.html` using the design system palette with:
     1) **Executive Health Banner:** Date/time, Subnet, Health Score (0–100),
        Scan-over-Scan Trend sentence, and 4 Activity Readiness badges.
     2) **Top 3 Priority Actions Today:** Clear checklist callout box.
     3) **Device & Ping Statistics Table:** Nickname/Hostname, Vendor & Role, IP,
        MAC, **Average Latency**, **Maximum Latency**, **Packet Loss %**,
        Status badge, and `NEW` indicator.
     4) **Security & Port Findings:** Risk badges, plain-English meaning, and fix steps.
     5) **Beginner-Friendly Glossary:** 1-sentence definitions for Latency,
        Max Latency, Packet Loss, MAC Address, and Open Ports.

2. **PDF Export (`fpdf2`) in `blip/reporting/report_generator.py`:**
   - Ensure `fpdf2` is listed in `requirements.txt` and implement/update PDF
     generation so it mirrors the Executive Banner, Top 3 Actions, Device Table
     (including `max_latency`), Security Recommendations, and Glossary.
   - Wrap long cells with `multi_cell()` and normalize/sanitize non-Latin1 characters
     so built-in `fpdf2` Helvetica/Arial fonts never raise `UnicodeEncodeError`.

3. **Clipboard Summary Helper (`format_support_summary`):**
   - Add `format_support_summary(scan_data: dict, action_plan: dict, troubleshoot_result: dict | None = None) -> str`
     returning a clean, copy-paste-ready plain-text summary for ISP support or
     everyday sharing.