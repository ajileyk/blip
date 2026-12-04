"""Tkinter multi-page BLIP application window."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import sqlite3
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from blip.core.analyzer import (
    calculate_network_health,
    calculate_statistics,
    classify_status,
    flag_new_devices,
    generate_action_plan,
    security_recommendations,
)
from blip.core.scanner import (
    NetworkInfo,
    discover_devices,
    get_local_network_info,
    ping_metrics,
    scan_ports,
)
from blip.core.troubleshooter import get_default_gateway, run_quick_troubleshoot
from blip.database.db_manager import DatabaseManager
from blip.reporting.report_generator import (
    default_report_filename,
    format_support_summary,
    generate_html_report,
    generate_pdf_report,
)
from blip.gui.copy import (
    BUTTONS,
    DISPLAY_DURATIONS_SECONDS,
    EMPTY_STATES,
    ERROR_MESSAGES,
    LOADING_MESSAGES,
    RISK_LABELS,
    RISK_MEANINGS,
    TECHNICAL_HELP,
    TROUBLESHOOTER_STEPPER_LABELS,
)
from blip.gui.styles import (
    F_BODY,
    F_BODY_STRONG,
    F_H1,
    F_H2,
    F_H3,
    F_METRIC,
    F_SMALL,
    F_SMALL_STRONG,
    Card,
    apply_blip_theme,
    dp,
    draw_score_ring,
    make_figure,
    new_badge,
    open_help_modal,
    pill,
    style_axes,
    WARN_LATENCY_MS,
)
from blip.gui.theme import C, SP


_DEVICE_COLUMNS = (
    ("nickname", "Nickname", 180),
    ("hostname", "Hostname", 160),
    ("identity", "Vendor / Role", 180),
    ("ip_address", "IP", 130),
    ("mac_address", "MAC Address", 165),
    ("avg_latency_ms", "Avg Latency", 110),
    ("max_latency_ms", "Max Latency", 110),
    ("packet_loss_pct", "Packet Loss", 110),
    ("status", "Status", 125),
)


class BlipApp(tk.Tk):
    """Five-view desktop dashboard with background network operations."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        super().__init__()
        self.title("BLIP Network Monitor")
        self.geometry("1360x820")
        self.minsize(1120, 700)
        self.style = apply_blip_theme(self)
        self.database = database or DatabaseManager()
        self.database.initialize()

        self.network_info: NetworkInfo | None = None
        self.devices: list[dict[str, object]] = []
        self.action_plan: dict[str, object] | None = None
        self.troubleshoot_result: dict[str, object] | None = None
        self.report_history: list[dict[str, object]] = []
        self.status = tk.StringVar(value="Starting BLIP…")
        self._pages: dict[str, tk.Frame] = {}
        self._scan_cancel: threading.Event | None = None
        self._scan_running = False
        self._troubleshooting = False
        self._trouble_animation_step = 0
        self._trouble_animation_after: str | None = None
        self._selected_device: dict[str, object] | None = None
        self._sort_column = "ip_address"
        self._sort_reverse = False
        self._current_alert_key: tuple[object, ...] | None = None
        self._dismissed_alert_key: tuple[object, ...] | None = None
        self.alert_latency_threshold_ms = 80.0
        self.alert_packet_loss_threshold_pct = 5.0
        self._live_watch_event: threading.Event | None = None
        self._live_watch_running = False
        self._live_watch_generation = 0
        self._live_samples: deque[float | None] = deque(maxlen=30)
        self._live_line = None
        self._live_fill = None
        self._live_loss_markers = None
        self._live_latest_marker = None
        self._live_canvas = None
        self._live_figure = None
        self._live_axes = None
        self._checked_actions: set[str] = set()
        self._copy_toast_after: str | None = None
        self._copy_previous_status = "Ready"
        self._last_scan_timestamp: str | None = None
        self._closing = False

        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        threading.Thread(target=self._network_info_worker, daemon=True).start()

    def _build_layout(self) -> None:
        shell = tk.Frame(self, bg=C["canvas"])
        shell.pack(fill=tk.BOTH, expand=True)
        shell.grid_columnconfigure(1, weight=1)
        shell.grid_rowconfigure(0, weight=1)

        self.sidebar = tk.Frame(
            shell,
            bg=C["sidebar_bg"],
            width=dp(232, self),
        )
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)
        self.main_area = tk.Frame(shell, bg=C["canvas"])
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(3, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self._build_sidebar()
        self._build_scan_bar()
        self.alert_host = tk.Frame(self.main_area, bg=C["canvas"])
        self.alert_host.grid(row=1, column=0, sticky="ew", padx=SP[8], pady=(SP[3], 0))
        self.page_host = tk.Frame(self.main_area, bg=C["canvas"])
        self.page_host.grid(
            row=3,
            column=0,
            sticky="nsew",
            padx=SP[8],
            pady=(SP[3], SP[8]),
        )
        self._pages = {
            "Dashboard": self._dashboard_page(),
            "Devices": self._devices_page(),
            "Ping Test": self._ping_page(),
            "Reports": self._reports_page(),
            "Security": self._security_page(),
        }
        self.show_page("Dashboard")

    def _build_sidebar(self) -> None:
        logo = tk.Frame(self.sidebar, bg=C["sidebar_bg"])
        logo.pack(fill=tk.X, padx=SP[6], pady=(SP[6], SP[8]))
        tk.Label(
            logo,
            text="●",
            bg=C["sidebar_bg"],
            fg=C["sidebar_accent"],
            font=("Segoe UI", 18, "bold"),
        ).pack(side=tk.LEFT, padx=(0, SP[2]))
        tk.Label(
            logo,
            text="BLIP",
            bg=C["sidebar_bg"],
            fg=C["text_on_primary"],
            font=("Segoe UI Semibold", 20),
        ).pack(side=tk.LEFT)

        self.nav_items: dict[str, tuple[tk.Frame, tk.Label, tk.Frame]] = {}
        for name in ("Dashboard", "Devices", "Ping Test", "Reports", "Security"):
            item = tk.Frame(self.sidebar, bg=C["sidebar_bg"], height=SP[10] + SP[1])
            item.pack(fill=tk.X, padx=SP[2], pady=2)
            item.pack_propagate(False)
            accent = tk.Frame(item, bg=C["sidebar_bg"], width=3)
            accent.pack(side=tk.LEFT, fill=tk.Y)
            label = tk.Label(
                item,
                text=name,
                anchor=tk.W,
                bg=C["sidebar_bg"],
                fg=C["sidebar_text"],
                font=F_BODY_STRONG,
                padx=SP[3],
                cursor="hand2",
            )
            label.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.nav_items[name] = (item, label, accent)
            for widget in (item, label):
                widget.bind("<Button-1>", lambda event, page=name: self.show_page(page))
                widget.bind("<Enter>", lambda event, page=name: self._nav_hover(page, True))
                widget.bind("<Leave>", lambda event, page=name: self._nav_hover(page, False))

        footer = tk.Frame(self.sidebar, bg=C["sidebar_bg"])
        footer.pack(side=tk.BOTTOM, fill=tk.X, padx=SP[4], pady=SP[4])
        tk.Frame(footer, bg=C["sidebar_divider"], height=1).pack(fill=tk.X, pady=(0, SP[3]))
        tk.Label(
            footer,
            text="Everything stays on this PC.",
            bg=C["sidebar_bg"],
            fg=C["sidebar_text_dim"],
            font=F_SMALL,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            footer,
            textvariable=self.status,
            bg=C["sidebar_bg"],
            fg=C["sidebar_text"],
            font=F_SMALL,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=dp(200, self),
        ).pack(fill=tk.X, pady=(SP[1], 0))

    def _nav_hover(self, name: str, hovering: bool) -> None:
        if name == getattr(self, "_active_page", None):
            return
        item, label, _ = self.nav_items[name]
        background = C["sidebar_hover"] if hovering else C["sidebar_bg"]
        item.configure(bg=background)
        label.configure(bg=background)

    def _build_scan_bar(self) -> None:
        bar = tk.Frame(self.main_area, bg=C["card"], height=SP[12] + SP[4])
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(1, weight=1)
        controls = tk.Frame(bar, bg=C["card"])
        controls.pack(side=tk.LEFT, fill=tk.Y, padx=(SP[8], SP[4]))
        self.scan_button = ttk.Button(
            controls,
            text=BUTTONS["scan_network"],
            style="Primary.TButton",
            command=self.start_scan,
        )
        self.scan_button.pack(side=tk.LEFT, pady=SP[3])
        self.cancel_button = ttk.Button(
            controls,
            text=BUTTONS["cancel"],
            style="Secondary.TButton",
            command=self.cancel_scan,
        )

        self.last_scan_label = tk.StringVar(value="Detecting your network…")
        self.last_scan = ttk.Label(bar, textvariable=self.last_scan_label, style="Muted.TLabel")
        self.last_scan.pack(side=tk.LEFT, padx=SP[3])
        progress_area = tk.Frame(bar, bg=C["card"])
        self.progress_area = progress_area
        self.scan_progress = ttk.Progressbar(
            progress_area,
            style="Blip.Horizontal.TProgressbar",
            mode="determinate",
            length=SP[12] * 5,
            maximum=1,
        )
        self.scan_progress.pack(side=tk.LEFT, padx=(0, SP[2]), pady=SP[4])
        self.progress_label = ttk.Label(
            progress_area,
            text=LOADING_MESSAGES["scan_progress"].format(completed=0, total=0),
            style="Muted.TLabel",
        )
        self.progress_label.pack(side=tk.LEFT)
        self.help_button = ttk.Button(
            bar,
            text="?  What do these numbers mean?",
            style="Ghost.TButton",
            command=lambda: open_help_modal(self),
        )
        self.help_button.pack(side=tk.RIGHT, padx=SP[6])
        tk.Frame(bar, bg=C["border"], height=1).place(relx=0, rely=1, relwidth=1, anchor="sw")

    def show_page(self, name: str) -> None:
        for page in self._pages.values():
            page.pack_forget()
        self._pages[name].pack(fill=tk.BOTH, expand=True)
        self._active_page = name
        for page_name, (item, label, accent) in self.nav_items.items():
            active = page_name == name
            background = C["sidebar_active"] if active else C["sidebar_bg"]
            item.configure(bg=background)
            label.configure(
                bg=background,
                fg=C["text_on_primary"] if active else C["sidebar_text"],
            )
            accent.configure(bg=C["sidebar_accent"] if active else C["sidebar_bg"])

    def _page_header(self, parent: tk.Misc, title: str, subtitle: str) -> None:
        header = tk.Frame(parent, bg=C["canvas"])
        header.pack(fill=tk.X, pady=(0, SP[5]))
        tk.Label(
            header,
            text=title,
            bg=C["canvas"],
            fg=C["text"],
            font=F_H1,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            header,
            text=subtitle,
            bg=C["canvas"],
            fg=C["text_muted"],
            font=F_BODY,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(SP[1], 0))

    def _scrollable_content(self, parent: tk.Misc) -> tk.Frame:
        container = tk.Frame(parent, bg=C["canvas"])
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(
            container,
            bg=C["canvas"],
            highlightthickness=0,
            borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(
            container,
            orient=tk.VERTICAL,
            command=canvas.yview,
            style="Vertical.TScrollbar",
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        content = tk.Frame(canvas, bg=C["canvas"])
        window = canvas.create_window((0, 0), window=content, anchor=tk.NW)
        content.bind(
            "<Configure>",
            lambda event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(window, width=event.width),
        )
        canvas.bind_all(
            "<MouseWheel>",
            lambda event: canvas.yview_scroll(-int(event.delta / 120), "units")
            if canvas.winfo_ismapped()
            else None,
        )
        return content

    def _dashboard_page(self) -> tk.Frame:
        page = tk.Frame(self.page_host, bg=C["canvas"])
        content = self._scrollable_content(page)
        self._page_header(
            content,
            "Dashboard",
            "A clear picture of your network health and what to do next.",
        )

        summary_row = tk.Frame(content, bg=C["canvas"])
        summary_row.pack(fill=tk.X, pady=(0, SP[4]))
        summary_row.grid_columnconfigure(0, weight=1, uniform="dashboard")
        summary_row.grid_columnconfigure(1, weight=1, uniform="dashboard")
        self._dashboard_stacked = False

        self.health_card = Card(summary_row, pad=SP[5])
        self.health_card.grid(row=0, column=0, sticky="nsew", padx=(0, SP[2]))
        self._build_health_card(self.health_card.body)
        self.readiness_card = Card(summary_row, pad=SP[5])
        self.readiness_card.grid(row=0, column=1, sticky="nsew", padx=(SP[2], 0))
        self._build_readiness_card(self.readiness_card.body)
        summary_row.bind("<Configure>", self._reflow_dashboard_cards)

        self.trouble_card = Card(content, pad=SP[5])
        self.trouble_card.pack(fill=tk.X, pady=(0, SP[4]))
        self._build_troubleshooter_card(self.trouble_card.body)
        self._refresh_dashboard()
        return page

    def _reflow_dashboard_cards(self, event: tk.Event) -> None:
        stacked = event.width < dp(960, self)
        if stacked == self._dashboard_stacked:
            return
        self._dashboard_stacked = stacked
        if stacked:
            self.health_card.grid_forget()
            self.readiness_card.grid_forget()
            self.health_card.pack(fill=tk.X, pady=(0, SP[3]))
            self.readiness_card.pack(fill=tk.X)
        else:
            self.health_card.pack_forget()
            self.readiness_card.pack_forget()
            self.health_card.grid(row=0, column=0, sticky="nsew", padx=(0, SP[2]))
            self.readiness_card.grid(row=0, column=1, sticky="nsew", padx=(SP[2], 0))

    def _build_health_card(self, parent: tk.Misc) -> None:
        header = tk.Frame(parent, bg=C["card"])
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="Network Health",
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(side=tk.LEFT)
        ttk.Button(
            header,
            text="? Help",
            style="Ghost.TButton",
            command=lambda: open_help_modal(self),
        ).pack(side=tk.RIGHT)
        tk.Label(
            parent,
            text="How your network is doing right now.",
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(SP[1], SP[3]))

        summary = tk.Frame(parent, bg=C["card"])
        summary.pack(fill=tk.BOTH, expand=True)
        self.score_canvas = tk.Canvas(
            summary,
            width=176,
            height=176,
            bg=C["card"],
            highlightthickness=0,
        )
        self.score_canvas.pack(side=tk.LEFT, padx=(0, SP[3]))
        details = tk.Frame(summary, bg=C["card"])
        details.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.score_pill_slot = tk.Frame(details, bg=C["card"])
        self.score_pill_slot.pack(anchor=tk.W, pady=(SP[2], SP[1]))
        self.score_summary = tk.Label(
            details,
            text="Run a scan to see your score.",
            bg=C["card"],
            fg=C["text_secondary"],
            font=F_BODY,
            justify=tk.LEFT,
            wraplength=300,
            anchor=tk.W,
        )
        self.score_summary.pack(fill=tk.X, pady=(0, SP[3]))
        metrics = tk.Frame(details, bg=C["card"])
        metrics.pack(fill=tk.X, side=tk.BOTTOM)
        self.metric_values: dict[str, tk.Label] = {}
        for index, (key, label) in enumerate((
            ("devices", "Devices"),
            ("average", "Avg latency"),
            ("loss", "Packet loss"),
        )):
            metrics.grid_columnconfigure(index, weight=1, uniform="score-metrics")
            tile = tk.Frame(
                metrics,
                bg=C["card_inset"],
                highlightthickness=1,
                highlightbackground=C["border"],
            )
            tile.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else SP[1], 0))
            value = tk.Label(
                tile,
                text="—",
                bg=C["card_inset"],
                fg=C["text"],
                font=F_METRIC,
            )
            value.pack(anchor=tk.W, padx=SP[2], pady=(SP[1], 0))
            tk.Label(
                tile,
                text=label,
                bg=C["card_inset"],
                fg=C["text_muted"],
                font=F_SMALL,
            ).pack(anchor=tk.W, padx=SP[2], pady=(0, SP[1]))
            self.metric_values[key] = value

    def _build_readiness_card(self, parent: tk.Misc) -> None:
        tk.Label(
            parent,
            text="What can your network handle?",
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            parent,
            text="Readiness is based on average latency and packet loss.",
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(SP[1], SP[3]))
        grid = tk.Frame(parent, bg=C["card"])
        grid.pack(fill=tk.BOTH, expand=True)
        self.readiness_widgets: dict[str, tuple[tk.Frame, tk.Frame, tk.Label]] = {}
        items = (
            ("video_calls", "Video Calls"),
            ("online_gaming", "Online Gaming"),
            ("hd_streaming", "HD Streaming"),
            ("web_browsing", "Web Browsing"),
        )
        for index, (key, label) in enumerate(items):
            row, column = divmod(index, 2)
            grid.grid_columnconfigure(column, weight=1, uniform="readiness")
            grid.grid_rowconfigure(row, weight=1, uniform="readiness")
            tile = tk.Frame(
                grid,
                bg=C["card_inset"],
                highlightthickness=1,
                highlightbackground=C["border"],
            )
            tile.grid(
                row=row,
                column=column,
                sticky="nsew",
                padx=(0 if column == 0 else SP[2], 0),
                pady=(0 if row == 0 else SP[2], 0),
            )
            tk.Label(
                tile,
                text=label,
                bg=C["card_inset"],
                fg=C["text"],
                font=F_H3,
                anchor=tk.W,
            ).pack(fill=tk.X, padx=SP[2], pady=(SP[2], SP[1]))
            status_slot = tk.Frame(tile, bg=C["card_inset"])
            status_slot.pack(anchor=tk.W, padx=SP[2])
            reason = tk.Label(
                tile,
                text="Run a scan to check readiness.",
                bg=C["card_inset"],
                fg=C["text_muted"],
                font=F_SMALL,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=230,
            )
            reason.pack(fill=tk.X, padx=SP[2], pady=(SP[1], SP[2]))
            self.readiness_widgets[key] = (status_slot, tile, reason)

    def _build_troubleshooter_card(self, parent: tk.Misc) -> None:
        header = tk.Frame(parent, bg=C["card"])
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="Is it your Wi-Fi, your router, or your internet provider?",
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.troubleshoot_button = ttk.Button(
            header,
            text=BUTTONS["check_connection"],
            style="Primary.TButton",
            command=self.start_troubleshoot,
        )
        self.troubleshoot_button.pack(side=tk.RIGHT, padx=(SP[2], 0))
        self.stepper_canvas = tk.Canvas(
            parent,
            height=150,
            bg=C["card"],
            highlightthickness=0,
        )
        self.stepper_canvas.pack(fill=tk.X, pady=(SP[3], SP[2]))
        self.stepper_canvas.bind(
            "<Configure>",
            lambda event: self._draw_troubleshooter_stepper(),
        )
        self.trouble_diagnosis = tk.Frame(
            parent,
            bg=C["card_inset"],
            highlightthickness=1,
            highlightbackground=C["border"],
        )
        self.trouble_diagnosis.pack(fill=tk.X)
        self._draw_troubleshooter_stepper()
        self._render_troubleshoot_diagnosis()

    def _readiness_kind(self, status: str) -> str:
        if status.lower() == "ready":
            return "ok"
        if status.lower() == "limited":
            return "warn"
        return "bad"

    def _refresh_dashboard(self) -> None:
        if not hasattr(self, "score_canvas"):
            return
        if self.action_plan is None:
            draw_score_ring(self.score_canvas, None)
            self.score_summary.configure(text=EMPTY_STATES["no_scan_score"]["message"])
            for child in self.score_pill_slot.winfo_children():
                child.destroy()
            for value in self.metric_values.values():
                value.configure(text="—")
            health = {}
        else:
            health = self.action_plan.get("health", {})
            score = health.get("score") if isinstance(health, dict) else None
            draw_score_ring(self.score_canvas, score if isinstance(score, int) else None)
            label = str(health.get("label", "Not available")) if isinstance(health, dict) else "Not available"
            summary = {
                "Excellent": "Your network is responding quickly and consistently.",
                "Good": "Your network is working well, with a few things to keep an eye on.",
                "Fair": "Some devices may feel slow or inconsistent.",
                "Needs Attention": "Several devices are not responding as expected.",
            }.get(label, "Run a scan to see how your network is doing.")
            self.score_summary.configure(text=summary)
            for child in self.score_pill_slot.winfo_children():
                child.destroy()
            kind = "ok" if label in {"Excellent", "Good"} else "warn" if label == "Fair" else "bad"
            pill(self.score_pill_slot, label, kind).pack(anchor=tk.W)
            stats = calculate_statistics(self.devices)
            self.metric_values["devices"].configure(text=str(len(self.devices)))
            average = stats["average_latency_ms"]
            loss_avg = stats["average_packet_loss"]
            self.metric_values["average"].configure(
                text=f"{average:.0f} ms" if average is not None else "—"
            )
            self.metric_values["loss"].configure(
                text=f"{loss_avg:.1f}%" if loss_avg is not None else "—"
            )

        readiness = health.get("activity_readiness", {}) if isinstance(health, dict) else {}
        for key, (status_slot, tile, reason_label) in self.readiness_widgets.items():
            item = readiness.get(key, {}) if isinstance(readiness, dict) else {}
            status = str(item.get("status", "Not ready")) if isinstance(item, dict) else "Not ready"
            reason = str(item.get("reason", "Run a scan to check readiness.")) if isinstance(item, dict) else ""
            for child in status_slot.winfo_children():
                child.destroy()
            pill(status_slot, status, self._readiness_kind(status)).pack(anchor=tk.W)
            reason_label.configure(
                text=reason or "Run a scan to check readiness.",
            )
        if hasattr(self, "stepper_canvas"):
            self._draw_troubleshooter_stepper()
            self._render_troubleshoot_diagnosis()

    def _draw_troubleshooter_stepper(self) -> None:
        canvas = getattr(self, "stepper_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 600)
        xs = (width * 0.18, width * 0.5, width * 0.82)
        center_y = 40
        radius = 18
        result = self.troubleshoot_result or {}
        hops = result.get("hops", {}) if isinstance(result, dict) else {}
        hops = hops if isinstance(hops, dict) else {}
        adapter = hops.get("adapter", {})
        gateway = hops.get("gateway", {})
        internet = hops.get("internet", {})
        dns = hops.get("dns", {})

        if self._troubleshooting:
            active = self._trouble_animation_step % 3
            states = [
                {"kind": "info", "glyph": "…" if index == active else "–", "detail": "Checking…"}
                for index in range(3)
            ]
        elif self.troubleshoot_result is None:
            states = [
                {"kind": "neutral", "glyph": "–", "detail": "Not checked"},
                {"kind": "neutral", "glyph": "–", "detail": "Not checked"},
                {"kind": "neutral", "glyph": "–", "detail": "Not checked"},
            ]
        else:
            adapter_ok = bool(adapter.get("connected"))
            gateway_ok = bool(gateway.get("reachable"))
            internet_ok = bool(internet.get("reachable"))
            dns_ok = bool(dns.get("resolved"))
            states = [
                {
                    "kind": "ok" if adapter_ok else "bad",
                    "glyph": "✓" if adapter_ok else "✕",
                    "detail": "Connected" if adapter_ok else "Not connected",
                },
                {
                    "kind": "ok" if gateway_ok else "bad",
                    "glyph": "✓" if gateway_ok else "✕",
                    "detail": (
                        f"{gateway.get('avg_latency_ms'):.0f} ms"
                        if gateway_ok and isinstance(gateway.get("avg_latency_ms"), (int, float))
                        else "Connected" if gateway_ok else "Not responding"
                    ),
                },
                {
                    "kind": "ok" if internet_ok and dns_ok else "warn" if internet_ok else "bad",
                    "glyph": "✓" if internet_ok and dns_ok else "▲" if internet_ok else "✕",
                    "detail": (
                        "Connected" if internet_ok and dns_ok
                        else "DNS needs attention" if internet_ok
                        else "Not responding"
                    ),
                },
            ]

        first_failure = next(
            (index for index, state in enumerate(states) if state["kind"] in {"bad", "warn"}),
            None,
        )
        for index in range(2):
            left = xs[index] + radius
            right = xs[index + 1] - radius
            left_kind = states[index]["kind"]
            right_kind = states[index + 1]["kind"]
            if self._troubleshooting:
                color, dash = C["primary"], (4, 3)
            elif left_kind == "ok" and right_kind == "ok":
                color, dash = C["ok_solid"], None
            elif right_kind in {"bad", "warn"}:
                color, dash = C["bad_solid"], (6, 4)
            elif right_kind == "neutral":
                color, dash = C["border_strong"], None
            else:
                color, dash = C["border_strong"], None
            canvas.create_line(
                left,
                center_y,
                right,
                center_y,
                fill=color,
                width=3,
                dash=dash,
            )

        for index, (x, label, state) in enumerate(
            zip(xs, TROUBLESHOOTER_STEPPER_LABELS, states)
        ):
            style = {
                "ok": ("ok_bg", "ok_solid", "ok_fg"),
                "warn": ("warn_bg", "warn_solid", "warn_fg"),
                "bad": ("bad_bg", "bad_solid", "bad_fg"),
                "info": ("info_bg", "info_solid", "info_fg"),
                "neutral": ("neutral_bg", "border_strong", "neutral_fg"),
            }[state["kind"]]
            canvas.create_oval(
                x - radius,
                center_y - radius,
                x + radius,
                center_y + radius,
                fill=C[style[0]],
                outline=C[style[1]],
                width=2,
            )
            canvas.create_text(
                x,
                center_y,
                text=state["glyph"],
                fill=C[style[2]],
                font=F_BODY_STRONG,
            )
            canvas.create_text(
                x,
                center_y + 36,
                text=label,
                fill=C["text"],
                font=F_H3,
            )
            canvas.create_text(
                x,
                center_y + 57,
                text=state["detail"],
                fill=C["text_secondary"],
                font=F_SMALL,
            )
            if index == first_failure:
                canvas.create_text(
                    x,
                    center_y + 79,
                    text="Likely the problem",
                    fill=C["info_fg"],
                    font=F_SMALL_STRONG,
                )

    def _render_troubleshoot_diagnosis(self) -> None:
        if not hasattr(self, "trouble_diagnosis"):
            return
        for child in self.trouble_diagnosis.winfo_children():
            child.destroy()

        result = self.troubleshoot_result
        if self._troubleshooting:
            title = "Checking your Wi-Fi, router, and internet provider…"
            explanation = "This usually takes a few seconds."
            actions: list[str] = []
            kind = "info"
            tested = ""
        elif result is None:
            title = "Find where the connection is slowing down."
            explanation = "Check your Wi-Fi, router, and internet provider in three quick steps."
            actions = []
            kind = "neutral"
            tested = ""
        else:
            title = str(result.get("verdict_title", "Connection check complete"))
            explanation = str(result.get("explanation", ""))
            actions = result.get("recommended_actions", [])
            if not isinstance(actions, list):
                actions = []
            fault = result.get("fault_layer")
            kind = "ok" if fault == "none" else "bad" if fault in {"adapter", "router", "isp"} else "warn"
            tested = f"Tested just now · {datetime.now().astimezone().strftime('%I:%M %p').lstrip('0')}"

        accent = {
            "ok": C["ok_solid"],
            "bad": C["bad_solid"],
            "warn": C["warn_solid"],
            "info": C["info_solid"],
            "neutral": C["border_strong"],
        }[kind]
        tk.Frame(self.trouble_diagnosis, bg=accent, width=4).pack(side=tk.LEFT, fill=tk.Y)
        content = tk.Frame(self.trouble_diagnosis, bg=C["card_inset"])
        content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=SP[3], pady=SP[3])
        tk.Label(
            content,
            text=title,
            bg=C["card_inset"],
            fg=C["text"],
            font=F_H3,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=900,
        ).pack(fill=tk.X)
        tk.Label(
            content,
            text=explanation,
            bg=C["card_inset"],
            fg=C["text_secondary"],
            font=F_BODY,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=900,
        ).pack(fill=tk.X, pady=(SP[1], SP[2]))
        if actions:
            tk.Label(
                content,
                text="What to try",
                bg=C["card_inset"],
                fg=C["text"],
                font=F_BODY_STRONG,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(0, SP[1]))
            for index, action in enumerate(actions[:4], start=1):
                tk.Label(
                    content,
                    text=f"{index}. {action}",
                    bg=C["card_inset"],
                    fg=C["text_secondary"],
                    font=F_BODY,
                    anchor=tk.W,
                    justify=tk.LEFT,
                    wraplength=900,
                ).pack(fill=tk.X)
        if tested:
            tk.Label(
                content,
                text=tested,
                bg=C["card_inset"],
                fg=C["text_muted"],
                font=F_SMALL,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(SP[2], 0))

    def start_troubleshoot(self) -> None:
        if self._troubleshooting:
            return
        self._troubleshooting = True
        self._trouble_animation_step = 0
        self.troubleshoot_result = None
        self.troubleshoot_button.configure(
            text=LOADING_MESSAGES["checking"],
            state=tk.DISABLED,
        )
        self._draw_troubleshooter_stepper()
        self._render_troubleshoot_diagnosis()
        self._animate_troubleshooter()
        threading.Thread(target=self._troubleshoot_worker, daemon=True).start()

    def _animate_troubleshooter(self) -> None:
        if not self._troubleshooting:
            return
        self._trouble_animation_step += 1
        self._draw_troubleshooter_stepper()
        self._trouble_animation_after = self.after(450, self._animate_troubleshooter)

    def _troubleshoot_worker(self) -> None:
        try:
            result = run_quick_troubleshoot()
            self.after(0, self._troubleshoot_complete, result)
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, self._troubleshoot_failed, str(exc))

    def _troubleshoot_complete(self, result: dict[str, object]) -> None:
        self._troubleshooting = False
        self.troubleshoot_result = result
        self.troubleshoot_button.configure(text="Check again", state=tk.NORMAL)
        if self._trouble_animation_after is not None:
            self.after_cancel(self._trouble_animation_after)
            self._trouble_animation_after = None
        self._draw_troubleshooter_stepper()
        self._render_troubleshoot_diagnosis()
        self.status.set(str(result.get("verdict_title", "Connection check complete")))

    def _troubleshoot_failed(self, error: str) -> None:
        self._troubleshooting = False
        self.troubleshoot_button.configure(text="Try again", state=tk.NORMAL)
        if self._trouble_animation_after is not None:
            self.after_cancel(self._trouble_animation_after)
            self._trouble_animation_after = None
        self.troubleshoot_result = {
            "fault_layer": "unknown",
            "verdict_title": "The connection check could not finish.",
            "explanation": error,
            "recommended_actions": ["Check your connection, then try the test again."],
        }
        self._draw_troubleshooter_stepper()
        self._render_troubleshoot_diagnosis()
        self.status.set("Connection check failed")

    def _devices_page(self) -> tk.Frame:
        page = tk.Frame(self.page_host, bg=C["canvas"])
        self._page_header(
            page,
            "Devices",
            "Devices found on your local network. Double-click a nickname to change it.",
        )
        toolbar = tk.Frame(page, bg=C["canvas"])
        toolbar.pack(fill=tk.X, pady=(0, SP[3]))
        self.devices_summary = tk.Label(
            toolbar,
            text="No devices found yet.",
            bg=C["canvas"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        )
        self.devices_summary.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.port_scan_button = ttk.Button(
            toolbar,
            text="Scan ports for selected device",
            style="Secondary.TButton",
            command=self.start_port_scan,
            state=tk.DISABLED,
        )
        self.port_scan_button.pack(side=tk.RIGHT)

        table_card = Card(page, pad=0)
        table_card.pack(fill=tk.BOTH, expand=True)
        table = tk.Frame(table_card.body, bg=C["card"])
        table.pack(fill=tk.BOTH, expand=True)
        self.device_canvas = tk.Canvas(
            table,
            bg=C["card"],
            highlightthickness=0,
            borderwidth=0,
        )
        self.device_vscroll = ttk.Scrollbar(
            table,
            orient=tk.VERTICAL,
            command=self.device_canvas.yview,
            style="Vertical.TScrollbar",
        )
        self.device_hscroll = ttk.Scrollbar(
            table,
            orient=tk.HORIZONTAL,
            command=self.device_canvas.xview,
        )
        self.device_canvas.configure(
            yscrollcommand=self.device_vscroll.set,
            xscrollcommand=self.device_hscroll.set,
        )
        self.device_canvas.grid(row=0, column=0, sticky="nsew")
        self.device_vscroll.grid(row=0, column=1, sticky="ns")
        self.device_hscroll.grid(row=1, column=0, sticky="ew")
        table.grid_rowconfigure(0, weight=1)
        table.grid_columnconfigure(0, weight=1)
        self.device_rows_frame = tk.Frame(self.device_canvas, bg=C["card"])
        self.device_window = self.device_canvas.create_window(
            (0, 0),
            window=self.device_rows_frame,
            anchor=tk.NW,
        )
        table_width = sum(column[2] for column in _DEVICE_COLUMNS)
        self.device_rows_frame.configure(width=table_width)
        self.device_canvas.configure(scrollregion=(0, 0, table_width, 1))
        for index, (_, label, width) in enumerate(_DEVICE_COLUMNS):
            self.device_rows_frame.grid_columnconfigure(
                index,
                minsize=width,
                weight=0,
            )
            heading = tk.Label(
                self.device_rows_frame,
                text=label,
                bg=C["card_inset"],
                fg=C["text_muted"],
                font=F_SMALL_STRONG,
                anchor=tk.W,
                padx=SP[2],
                height=2,
                cursor="hand2",
            )
            heading.grid(row=0, column=index, sticky="nsew")
            heading.bind(
                "<Button-1>",
                lambda event, key=_DEVICE_COLUMNS[index][0]: self._sort_device_rows(key),
            )
            tooltip_text = {
                "nickname": "A name you choose to recognize this device.",
                "hostname": "The name this device reports on your network.",
                "identity": "The maker and likely purpose of this device.",
                "ip_address": "This device's address on your local network.",
                "mac_address": TECHNICAL_HELP["mac_address"]["tooltip"],
                "avg_latency_ms": TECHNICAL_HELP["avg_latency"]["tooltip"],
                "max_latency_ms": TECHNICAL_HELP["max_latency"]["tooltip"],
                "packet_loss_pct": TECHNICAL_HELP["packet_loss"]["tooltip"],
                "status": TECHNICAL_HELP["status"]["tooltip"],
            }[_DEVICE_COLUMNS[index][0]]
            self._bind_tooltip(heading, tooltip_text)
            if not hasattr(self, "device_headers"):
                self.device_headers: dict[str, tk.Label] = {}
            self.device_headers[_DEVICE_COLUMNS[index][0]] = heading
        tk.Frame(self.device_rows_frame, bg=C["border"], height=1).grid(
            row=1,
            column=0,
            columnspan=len(_DEVICE_COLUMNS),
            sticky="ew",
        )
        self.device_rows_frame.bind(
            "<Configure>",
            lambda event: self.device_canvas.configure(
                scrollregion=self.device_canvas.bbox("all")
            ),
        )
        self._refresh_devices()
        return page

    def _bind_tooltip(self, widget: tk.Widget, text: str) -> None:
        state: dict[str, object] = {"after_id": None, "window": None}

        def show() -> None:
            state["after_id"] = None
            if not widget.winfo_exists():
                return
            x = widget.winfo_rootx()
            y = widget.winfo_rooty() + widget.winfo_height() + dp(4, self)
            window = tk.Toplevel(self)
            window.overrideredirect(True)
            window.configure(bg=C["sidebar_bg"])
            tk.Label(
                window,
                text=text,
                bg=C["sidebar_bg"],
                fg=C["text_on_primary"],
                font=F_SMALL,
                padx=dp(8, self),
                pady=dp(6, self),
                wraplength=dp(280, self),
                justify=tk.LEFT,
            ).pack()
            window.geometry(f"+{x}+{y}")
            state["window"] = window

        def schedule(event: tk.Event) -> None:
            _ = event
            state["after_id"] = widget.after(400, show)

        def hide(event: tk.Event) -> None:
            _ = event
            after_id = state["after_id"]
            if after_id is not None:
                widget.after_cancel(after_id)
                state["after_id"] = None
            window = state["window"]
            if isinstance(window, tk.Toplevel) and window.winfo_exists():
                window.destroy()
            state["window"] = None

        widget.bind("<Enter>", schedule)
        widget.bind("<Leave>", hide)
        widget.bind("<Button-1>", hide, add="+")

    def _sort_device_rows(self, key: str) -> None:
        if self._sort_column == key:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = key
            self._sort_reverse = False

        def sort_value(device: dict[str, object]) -> object:
            if key == "nickname":
                return str(device.get("nickname") or "")
            if key == "identity":
                return str(device.get("vendor") or "") + str(device.get("device_role") or "")
            value = device.get(key)
            if key in {"avg_latency_ms", "max_latency_ms", "packet_loss_pct"}:
                try:
                    return float(value or 0)
                except (TypeError, ValueError):
                    return -1.0
            return str(value or "")

        self.devices.sort(key=sort_value, reverse=self._sort_reverse)
        for column, heading in self.device_headers.items():
            label = next(item[1] for item in _DEVICE_COLUMNS if item[0] == column)
            arrow = " ▼" if self._sort_reverse else " ▲"
            heading.configure(text=label + (arrow if column == key else ""))
        self._refresh_devices()

    def _bind_row_selection(
        self,
        widget: tk.Widget,
        device: dict[str, object],
        row: tk.Frame,
    ) -> None:
        widget.bind(
            "<Button-1>",
            lambda event, selected=device: self._select_device(selected),
            add="+",
        )

    def _select_device(self, device: dict[str, object]) -> None:
        self._selected_device = device
        self.port_scan_button.configure(state=tk.NORMAL)
        for row, row_device, base in getattr(self, "device_row_items", []):
            background = C["row_selected"] if row_device is device else base

            def update_surface(widget: tk.Widget) -> None:
                if isinstance(widget, (tk.Frame, tk.Label)):
                    old_background = widget.cget("bg")
                    if old_background in {C["card"], C["row_alt"], C["row_selected"]}:
                        widget.configure(bg=background)
                for child in widget.winfo_children():
                    update_surface(child)

            update_surface(row)

    def _begin_nickname_edit(self, device: dict[str, object]) -> None:
        mac = str(device.get("mac_address") or "")
        if not mac or mac.lower() in {"unknown", "unknown mac", "n/a"}:
            self.status.set("This device has no MAC address to save a nickname against.")
            return
        row = next(
            (row for row, item, _ in getattr(self, "device_row_items", []) if item is device),
            None,
        )
        if row is None:
            return
        nickname_cell = row.winfo_children()[0]
        for child in nickname_cell.winfo_children():
            child.destroy()
        entry = tk.Entry(
            nickname_cell,
            font=F_BODY,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=C["primary"],
        )
        entry.insert(0, str(device.get("nickname") or ""))
        entry.pack(fill=tk.X, expand=True)
        entry.focus_set()
        entry.select_range(0, tk.END)
        entry.bind("<Return>", lambda event: self._finish_nickname_edit(entry, device))
        entry.bind("<Escape>", lambda event: self._refresh_devices())
        entry.bind("<FocusOut>", lambda event: self._finish_nickname_edit(entry, device))

    def _finish_nickname_edit(
        self,
        entry: tk.Entry,
        device: dict[str, object],
    ) -> None:
        try:
            nickname = entry.get().strip()
        except tk.TclError:
            return
        if len(nickname) > 64:
            self.status.set("Nicknames must be 64 characters or fewer.")
            self._refresh_devices()
            return
        try:
            entry.destroy()
        except tk.TclError:
            return
        mac = str(device.get("mac_address") or "")
        threading.Thread(
            target=self._nickname_worker,
            args=(device, mac, nickname),
            daemon=True,
        ).start()

    def _nickname_worker(
        self,
        device: dict[str, object],
        mac_address: str,
        nickname: str,
    ) -> None:
        try:
            self.database.set_device_nickname(mac_address, nickname)
            self.after(0, self._nickname_saved, device, nickname)
        except sqlite3.Error as exc:
            self.after(0, self._nickname_failed, str(exc))

    def _nickname_saved(self, device: dict[str, object], nickname: str) -> None:
        device["nickname"] = nickname
        self.status.set("Nickname saved.")
        self._refresh_devices()

    def _nickname_failed(self, error: str) -> None:
        self.status.set("Nickname could not be saved.")
        messagebox.showerror("Could not save nickname", error)
        self._refresh_devices()

    def _refresh_devices(self) -> None:
        if not hasattr(self, "device_rows_frame"):
            return
        for child in self.device_rows_frame.winfo_children():
            if int(child.grid_info().get("row", 0)) > 1:
                child.destroy()
        self.device_row_items: list[tuple[tk.Frame, dict[str, object], str]] = []
        selected_exists = False
        for row_index, device in enumerate(self.devices):
            base = C["row_alt"] if row_index % 2 == 1 else C["card"]
            row = tk.Frame(
                self.device_rows_frame,
                bg=base,
                height=SP[10] + SP[1],
            )
            row.grid(
                row=row_index * 2 + 2,
                column=0,
                columnspan=len(_DEVICE_COLUMNS),
                sticky="ew",
            )
            row.grid_propagate(False)
            for column_index, (_, _, width) in enumerate(_DEVICE_COLUMNS):
                row.grid_columnconfigure(column_index, minsize=width, weight=0)
            if device is self._selected_device:
                selected_exists = True
                row.configure(bg=C["row_selected"])
            row_bg = C["row_selected"] if device is self._selected_device else base

            nickname_cell = tk.Frame(row, bg=row_bg)
            nickname_cell.grid(row=0, column=0, sticky="nsew", padx=(SP[5], SP[1]))
            nickname = str(device.get("nickname") or "—")
            nickname_label = tk.Label(
                nickname_cell,
                text=nickname,
                bg=row_bg,
                fg=C["text"] if nickname != "—" else C["text_disabled"],
                font=F_BODY_STRONG,
                anchor=tk.W,
                cursor="hand2",
            )
            nickname_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
            edit = tk.Label(
                nickname_cell,
                text="✎",
                bg=row_bg,
                fg=C["link"],
                font=F_SMALL,
                cursor="hand2",
            )
            edit.pack(side=tk.RIGHT, padx=(SP[1], 0))
            if device.get("is_new"):
                new_badge(nickname_cell).pack(side=tk.RIGHT, padx=(SP[1], 0))
            hostname = self._row_text(
                row,
                1,
                str(device.get("hostname") or "Unknown"),
                row_bg,
                C["text_muted"] if device.get("status") == "Unreachable" else C["text_secondary"],
            )
            identity_cell = tk.Frame(row, bg=row_bg)
            identity_cell.grid(row=0, column=2, sticky="nsew", padx=SP[1])
            vendor = str(device.get("vendor") or "Unknown Vendor")
            role = str(device.get("device_role") or "Local Device")
            pill(identity_cell, vendor, "info", glyph=False).pack(anchor=tk.W, side=tk.LEFT)
            pill(identity_cell, role, "neutral", glyph=False).pack(anchor=tk.W, side=tk.LEFT, padx=(SP[1], 0))

            self._row_text(
                row,
                3,
                str(device.get("ip_address") or "—"),
                row_bg,
                C["text_muted"] if device.get("status") == "Unreachable" else C["text_secondary"],
            )
            self._row_text(
                row,
                4,
                str(device.get("mac_address") or "—"),
                row_bg,
                C["text_muted"] if device.get("status") == "Unreachable" else C["text_secondary"],
            )
            unreachable = str(device.get("status", "")).lower() == "unreachable"
            average = device.get("avg_latency_ms", device.get("avg_latency", device.get("latency_ms")))
            maximum = device.get("max_latency_ms", device.get("max_latency"))
            self._row_text(
                row,
                5,
                "—" if unreachable or average is None else f"{float(average):.0f} ms",
                row_bg,
                C["text_muted"] if unreachable else C["warn_fg"] if average is not None and float(average) >= 100 else C["text_secondary"],
                anchor=tk.E,
            )
            self._row_text(
                row,
                6,
                "—" if unreachable or maximum is None else f"{float(maximum):.0f} ms",
                row_bg,
                C["text_muted"] if unreachable else C["warn_fg"] if maximum is not None and float(maximum) >= 100 else C["text_secondary"],
                anchor=tk.E,
            )
            loss = float(device.get("packet_loss_pct", device.get("packet_loss", 0)) or 0)
            self._row_text(
                row,
                7,
                "—" if unreachable else f"{loss:g}%",
                row_bg,
                C["text_muted"] if unreachable else C["bad_fg"] if loss >= 10 else C["warn_fg"] if loss > 0 else C["text_secondary"],
                anchor=tk.E,
                strong=loss > 0 and not unreachable,
            )
            status = str(device.get("status", "Unreachable"))
            kind = "ok" if status.lower() == "healthy" else "warn" if status.lower() == "slow" else "bad"
            status_cell = tk.Frame(row, bg=row_bg)
            status_cell.grid(row=0, column=8, sticky="nsew", padx=SP[1])
            pill(status_cell, status, kind).pack(anchor=tk.W)

            divider = tk.Frame(self.device_rows_frame, bg=C["divider"], height=1)
            divider.grid(
                row=row_index * 2 + 3,
                column=0,
                columnspan=len(_DEVICE_COLUMNS),
                sticky="sew",
            )
            self.device_row_items.append((row, device, base))
            def bind_row_widgets(widget: tk.Widget) -> None:
                self._bind_row_selection(widget, device, row)
                for child in widget.winfo_children():
                    bind_row_widgets(child)

            bind_row_widgets(row)
            for widget in (nickname_cell, nickname_label, edit):
                widget.bind(
                    "<Double-Button-1>",
                    lambda event, selected=device: self._begin_nickname_edit(selected),
                )

        if not selected_exists:
            self._selected_device = None
            self.port_scan_button.configure(state=tk.DISABLED)
        self.device_rows_frame.update_idletasks()
        table_width = sum(column[2] for column in _DEVICE_COLUMNS)
        self.device_canvas.configure(
            scrollregion=(0, 0, table_width, self.device_rows_frame.winfo_reqheight())
        )
        self.devices_summary.configure(
            text=f"{len(self.devices)} device(s) found."
            if self.devices
            else "No devices found yet. Run a scan to see what's connected."
        )
        self.device_rows_frame.update_idletasks()
        self.device_canvas.configure(scrollregion=self.device_canvas.bbox("all"))
        self._refresh_dashboard()

    def _row_text(
        self,
        row: tk.Frame,
        column: int,
        text: str,
        background: str,
        foreground: str | None = None,
        anchor: str = tk.W,
        strong: bool = False,
    ) -> tk.Label:
        cell = tk.Label(
            row,
            text=text,
            bg=background,
            fg=foreground or C["text_secondary"],
            font=F_BODY_STRONG if strong else F_BODY,
            anchor=anchor,
            padx=SP[1],
        )
        cell.grid(row=0, column=column, sticky="nsew")
        return cell

    def _network_info_worker(self) -> None:
        try:
            info = get_local_network_info()
            self.after(0, self._network_info_ready, info)
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, self._network_info_failed, str(exc))

    def _network_info_ready(self, info: NetworkInfo) -> None:
        self.network_info = info
        self.last_scan_label.set(f"Local IP: {info.ip_address} · Subnet: {info.subnet}")
        self.status.set("Ready")

    def _network_info_failed(self, error: str) -> None:
        self.status.set("Couldn't detect your network.")
        self._show_alert(
            "bad",
            "No network detected",
            f"{ERROR_MESSAGES['no_network']} {error}",
            ("network", error),
        )

    def start_scan(self) -> None:
        if self._scan_running:
            return
        if self.network_info is None:
            self.status.set("Still detecting your network. Try again in a moment.")
            return
        self._scan_running = True
        self._scan_cancel = threading.Event()
        self._set_scan_running(True)
        self.status.set("Scanning your local network…")
        threading.Thread(
            target=self._scan_worker,
            args=(self.network_info.subnet, self._scan_cancel),
            daemon=True,
        ).start()

    def cancel_scan(self) -> None:
        if self._scan_cancel is not None:
            self._scan_cancel.set()
            self.cancel_button.configure(state=tk.DISABLED)
            self.status.set("Stopping scan…")

    def _set_scan_running(self, running: bool) -> None:
        if running:
            self.scan_button.configure(text=LOADING_MESSAGES["scanning"], state=tk.DISABLED)
            self.last_scan.pack_forget()
            self.progress_area.pack(side=tk.LEFT, padx=SP[3])
            self.cancel_button.pack(side=tk.LEFT, padx=(SP[2], 0), pady=SP[3])
            self.cancel_button.configure(state=tk.NORMAL)
        else:
            self.scan_button.configure(text=BUTTONS["scan_network"], state=tk.NORMAL)
            self.progress_area.pack_forget()
            self.cancel_button.pack_forget()
            self.cancel_button.configure(state=tk.NORMAL)
            self.last_scan.pack(side=tk.LEFT, padx=SP[3])

    def _update_scan_progress(self, completed: int, total: int, found: int) -> None:
        self.scan_progress.configure(maximum=max(total, 1), value=completed)
        self.progress_label.configure(
            text=LOADING_MESSAGES["scan_progress"].format(
                completed=completed,
                total=total,
            )
            + f" · {found} found"
        )

    def _scan_worker(self, subnet: str, cancel_event: threading.Event) -> None:
        started = time.perf_counter()
        progress = [0, 0, 0]

        def progress_cb(completed: int, total: int, found: int) -> None:
            progress[:] = [completed, total, found]
            self.after(0, self._update_scan_progress, completed, total, found)

        try:
            devices = discover_devices(
                subnet,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )
            previous = self.database.get_previous_scan_summary()
            known_macs = self.database.get_known_macs()
            nicknames = self.database.get_nicknames()
            flag_new_devices(devices, known_macs)
            for device in devices:
                mac = str(device.get("mac_address") or "").strip().lower().replace("-", ":")
                device["nickname"] = nicknames.get(mac, "")
                device["status"] = classify_status(
                    device.get("avg_latency_ms"),
                    float(device.get("packet_loss_pct", 0) or 0),
                )
            plan = generate_action_plan(devices, previous)
            health = calculate_network_health(devices)
            stats = calculate_statistics(devices)
            duration = time.perf_counter() - started
            timestamp = datetime.now(timezone.utc).isoformat()
            self.database.save_scan(
                subnet,
                devices,
                duration,
                health_score=int(health["score"]),
                avg_latency=stats["average_latency_ms"],
                packet_loss=stats["average_packet_loss"],
            )
            self.database.upsert_device_profiles(devices, timestamp)
            self.after(
                0,
                self._scan_complete,
                devices,
                plan,
                cancel_event.is_set(),
                progress[0],
                progress[1],
                duration,
            )
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self.after(0, self._scan_failed, str(exc))

    def _scan_complete(
        self,
        devices: list[dict[str, object]],
        plan: dict[str, object],
        cancelled: bool,
        completed: int,
        total: int,
        duration: float,
    ) -> None:
        self._scan_running = False
        self._scan_cancel = None
        self._set_scan_running(False)
        self.devices = devices
        self.action_plan = plan
        self._selected_device = None
        self._last_scan_timestamp = (
            datetime.now().astimezone().strftime("%I:%M %p").lstrip("0")
        )
        self.ping_combo.configure(
            values=(
                "Default gateway",
                *[str(device.get("ip_address", "")) for device in devices],
            )
        )
        if self.ping_ip.get() not in self.ping_combo["values"]:
            self.ping_combo.current(0)
        self._refresh_devices()
        self._refresh_security()
        self._update_report_history()
        self._refresh_reports_page()
        self.last_scan_label.set(
            "Last scan: " + (self._last_scan_timestamp or "Unknown")
        )
        self._refresh_threshold_alert()
        if cancelled:
            self.status.set(
                ERROR_MESSAGES["scan_cancelled"].format(found=completed, total=total)
            )
        else:
            self.status.set(
                f"Scan complete: {len(devices)} device(s) found in {duration:.1f} sec"
            )

    def _scan_failed(self, error: str) -> None:
        self._scan_running = False
        self._scan_cancel = None
        self._set_scan_running(False)
        self.status.set("Scan failed.")
        self._show_alert("bad", "Scan failed", error, ("scan-error", error))
        messagebox.showerror("Scan failed", error)

    def _refresh_threshold_alert(self) -> None:
        def loss(device: dict[str, object]) -> float:
            return float(device.get("packet_loss_pct", device.get("packet_loss", 0)) or 0)

        def average(device: dict[str, object]) -> float:
            return float(
                device.get("avg_latency_ms", device.get("avg_latency", device.get("latency_ms", 0)))
                or 0
            )

        critical = [
            device for device in self.devices
            if str(device.get("status", "")).lower() == "unreachable"
            or loss(device) >= max(10.0, self.alert_packet_loss_threshold_pct * 2)
        ]
        warnings = [
            device for device in self.devices
            if (
                average(device) >= self.alert_latency_threshold_ms
                or loss(device) >= self.alert_packet_loss_threshold_pct
            )
        ]
        if critical:
            key = ("critical", tuple(str(item.get("ip_address")) for item in critical))
            self._current_alert_key = key
            self._show_alert(
                "bad",
                "A device needs attention",
                f"{len(critical)} device(s) are unreachable or have severe packet loss.",
                key,
            )
        elif warnings:
            key = ("warning", tuple(str(item.get("ip_address")) for item in warnings))
            self._current_alert_key = key
            max_loss = max(loss(item) for item in warnings)
            if max_loss >= self.alert_packet_loss_threshold_pct:
                message = ERROR_MESSAGES["packet_loss"].format(loss_pct=f"{max_loss:g}")
                title = "Some network checks were lost"
            else:
                max_average = max(average(item) for item in warnings)
                message = ERROR_MESSAGES["high_latency"].format(avg_latency_ms=f"{max_average:.0f}")
                title = "Your network may feel slow"
            self._show_alert("warn", title, message, key)
        else:
            self._current_alert_key = None
            self._dismissed_alert_key = None
            self._hide_alert()

    def _show_alert(
        self,
        kind: str,
        title: str,
        message: str,
        key: tuple[object, ...],
    ) -> None:
        self._hide_alert()
        self._current_alert_key = key
        if key == self._dismissed_alert_key:
            return
        bg = C["bad_bg"] if kind == "bad" else C["warn_bg"]
        fg = C["bad_fg"] if kind == "bad" else C["warn_fg"]
        accent = C["bad_solid"] if kind == "bad" else C["warn_solid"]
        card = Card(self.alert_host, accent=accent, pad=SP[3], bg=bg)
        card.pack(fill=tk.X)
        self.alert_card = card
        body = card.body
        glyph = "✕" if kind == "bad" else "▲"
        tk.Label(
            body,
            text=glyph,
            bg=bg,
            fg=fg,
            font=F_H2,
        ).pack(side=tk.LEFT, padx=(0, SP[2]))
        text_area = tk.Frame(body, bg=bg)
        text_area.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            text_area,
            text=title,
            bg=bg,
            fg=fg,
            font=F_BODY_STRONG,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            text_area,
            text=message,
            bg=bg,
            fg=C["text_secondary"],
            font=F_BODY,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=650,
        ).pack(fill=tk.X)
        ttk.Button(
            body,
            text=BUTTONS["view_details"],
            style="Ghost.TButton",
            command=lambda: self.show_page("Devices"),
        ).pack(side=tk.RIGHT, padx=(SP[2], 0))
        ttk.Button(
            body,
            text="✕",
            style="Ghost.TButton",
            command=lambda current=key: self._dismiss_alert(current),
        ).pack(side=tk.RIGHT)

    def _hide_alert(self) -> None:
        for child in self.alert_host.winfo_children():
            child.destroy()

    def _dismiss_alert(self, key: tuple[object, ...]) -> None:
        self._dismissed_alert_key = key
        self._hide_alert()

    def _ping_page(self) -> tk.Frame:
        page = tk.Frame(self.page_host, bg=C["canvas"])
        self._page_header(
            page,
            "Ping Test",
            "Watch response time and packet loss as they change.",
        )
        controls_card = Card(page, pad=SP[4])
        controls_card.pack(fill=tk.X, pady=(0, SP[3]))
        controls = tk.Frame(controls_card.body, bg=C["card"])
        controls.pack(fill=tk.X)
        tk.Label(
            controls,
            text="Watch",
            bg=C["card"],
            fg=C["text_secondary"],
            font=F_BODY,
        ).pack(side=tk.LEFT, padx=(0, SP[2]))
        self.ping_ip = tk.StringVar()
        self.ping_combo = ttk.Combobox(
            controls,
            textvariable=self.ping_ip,
            width=32,
            state="readonly",
            values=("Default gateway",),
        )
        self.ping_combo.pack(side=tk.LEFT)
        self.ping_combo.current(0)
        self.start_watch_button = ttk.Button(
            controls,
            text="Start Live Watch",
            style="Primary.TButton",
            command=self.start_ping,
        )
        self.start_watch_button.pack(side=tk.LEFT, padx=(SP[3], SP[2]))
        self.stop_watch_button = ttk.Button(
            controls,
            text="Stop Live Watch",
            style="Secondary.TButton",
            command=self.stop_ping,
            state=tk.DISABLED,
        )
        self.stop_watch_button.pack(side=tk.LEFT)
        self.ping_result = tk.StringVar(value=EMPTY_STATES["ping_test"]["message"])
        ttk.Label(
            controls,
            textvariable=self.ping_result,
            style="Muted.TLabel",
        ).pack(side=tk.RIGHT, padx=(SP[2], 0))

        chart_card = Card(page, pad=SP[4])
        chart_card.pack(fill=tk.BOTH, expand=True, pady=(0, SP[3]))
        tk.Label(
            chart_card.body,
            text="Live response time",
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(fill=tk.X)
        self.live_chart_frame = tk.Frame(chart_card.body, bg=C["card"])
        self.live_chart_frame.pack(fill=tk.BOTH, expand=True, pady=(SP[2], 0))
        self._create_live_chart()

        metrics_card = Card(page, pad=SP[4])
        metrics_card.pack(fill=tk.X)
        metrics = tk.Frame(metrics_card.body, bg=C["card"])
        metrics.pack(fill=tk.X)
        self.live_metric_values: dict[str, tk.Label] = {}
        for index, (key, title) in enumerate((
            ("average", "Avg Latency"),
            ("maximum", "Max Latency"),
            ("loss", "Packet Loss"),
        )):
            metrics.grid_columnconfigure(index, weight=1, uniform="live-metrics")
            tile = tk.Frame(
                metrics,
                bg=C["card_inset"],
                highlightthickness=1,
                highlightbackground=C["border"],
            )
            tile.grid(row=0, column=index, sticky="nsew", padx=SP[1])
            tk.Label(
                tile,
                text=title,
                bg=C["card_inset"],
                fg=C["text_muted"],
                font=F_SMALL,
            ).pack(anchor=tk.W, padx=SP[3], pady=(SP[2], 0))
            value = tk.Label(
                tile,
                text="—",
                bg=C["card_inset"],
                fg=C["text"],
                font=F_METRIC,
            )
            value.pack(anchor=tk.W, padx=SP[3], pady=(0, SP[2]))
            self.live_metric_values[key] = value
        tk.Label(
            metrics_card.body,
            text="Showing the last 30 checks.",
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(SP[2], 0))
        return page

    def _create_live_chart(self) -> None:
        if FigureCanvasTkAgg is None or Figure is None:
            ttk.Label(
                self.live_chart_frame,
                text="Install matplotlib to display the live chart.",
            ).pack(anchor=tk.W, pady=SP[3])
            return
        self._live_figure, self._live_axes = make_figure(7.2, 3.0, 100)
        axes = self._live_axes
        self._live_line, = axes.plot(
            [],
            [],
            color=C["primary"],
            linewidth=2.2,
            solid_capstyle="round",
        )
        self._live_fill = PolyCollection(
            [],
            facecolors=C["primary"],
            edgecolors="none",
            alpha=0.08,
        )
        axes.add_collection(self._live_fill)
        self._live_loss_markers, = axes.plot(
            [],
            [],
            marker="x",
            linestyle="none",
            color=C["bad_solid"],
            markersize=6,
            markeredgewidth=1.6,
        )
        self._live_latest_marker, = axes.plot(
            [],
            [],
            "o",
            markersize=7,
            markerfacecolor=C["card"],
            markeredgecolor=C["primary"],
            markeredgewidth=2,
        )
        axes.axhline(
            WARN_LATENCY_MS,
            color=C["warn_solid"],
            linewidth=1.2,
            linestyle=(0, (5, 4)),
        )
        axes.text(
            0.995,
            WARN_LATENCY_MS,
            " Slow above 100 ms",
            transform=axes.get_yaxis_transform(),
            ha="right",
            va="bottom",
            fontsize=9,
            color=C["warn_fg"],
        )
        axes.set_xlim(0, 29)
        axes.set_ylim(0, 150)
        axes.set_xticks((0, 10, 20, 29), ("30s ago", "20s ago", "10s ago", "Now"))
        axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{int(value)} ms"))
        style_axes(axes)
        self._live_canvas = FigureCanvasTkAgg(
            self._live_figure,
            master=self.live_chart_frame,
        )
        self._live_canvas.get_tk_widget().configure(
            bg=C["card"],
            highlightthickness=0,
        )
        self._live_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self._update_live_chart([])

    def _update_live_chart(self, samples: list[float | None]) -> None:
        if self._live_axes is None or self._live_canvas is None:
            return
        x_values = list(range(30 - len(samples), 30))
        y_values = [
            float(value) if value is not None else float("nan")
            for value in samples
        ]
        self._live_line.set_data(x_values, y_values)
        lost_x = [x for x, value in zip(x_values, samples) if value is None]
        self._live_loss_markers.set_data(lost_x, [0.0] * len(lost_x))
        valid = [
            (x, float(value))
            for x, value in zip(x_values, samples)
            if value is not None
        ]
        if valid:
            self._live_latest_marker.set_data([valid[-1][0]], [valid[-1][1]])
        else:
            self._live_latest_marker.set_data([], [])

        polygons: list[list[tuple[float, float]]] = []
        segment: list[tuple[float, float]] = []
        for x_value, sample in zip(x_values, samples):
            if sample is None:
                if segment:
                    polygons.append(
                        [(segment[0][0], 0.0), *segment, (segment[-1][0], 0.0)]
                    )
                    segment = []
            else:
                segment.append((x_value, float(sample)))
        if segment:
            polygons.append(
                [(segment[0][0], 0.0), *segment, (segment[-1][0], 0.0)]
            )
        self._live_fill.set_verts(polygons)
        maximum = max((value for value in samples if value is not None), default=0.0)
        self._live_axes.set_ylim(0, max(150, maximum * 1.25))
        self._live_axes.set_xlim(0, 29)
        self._live_canvas.draw_idle()

    def start_ping(self) -> None:
        if self._live_watch_running:
            return
        target = self.ping_ip.get().strip()
        allowed_targets = {"Default gateway"} | {
            str(device.get("ip_address", "")) for device in self.devices
        }
        if target not in allowed_targets:
            self.ping_result.set("Choose a device or the default gateway.")
            return
        self._live_watch_generation += 1
        generation = self._live_watch_generation
        self._live_watch_event = threading.Event()
        self._live_watch_running = True
        self._live_samples.clear()
        self._update_live_chart([])
        for value in self.live_metric_values.values():
            value.configure(text="—", fg=C["text"])
        self.start_watch_button.configure(state=tk.DISABLED)
        self.stop_watch_button.configure(state=tk.NORMAL)
        self.ping_result.set("Live Watch is running…")
        self.status.set("Live Watch running.")
        threading.Thread(
            target=self._live_watch_worker,
            args=(target, self._live_watch_event, generation),
            daemon=True,
        ).start()

    def stop_ping(self) -> None:
        if self._live_watch_event is not None:
            self._live_watch_event.set()
        if self._live_watch_running:
            self._live_watch_generation += 1
            self._live_watch_running = False
            self.start_watch_button.configure(state=tk.NORMAL)
            self.stop_watch_button.configure(state=tk.DISABLED)
            self.ping_result.set("Live Watch stopped.")
            self.status.set("Live Watch stopped.")

    def _live_watch_worker(
        self,
        target: str,
        stop_event: threading.Event,
        generation: int,
    ) -> None:
        try:
            address = get_default_gateway() if target == "Default gateway" else target
        except (OSError, ValueError, RuntimeError) as exc:
            if not stop_event.is_set() and not self._closing:
                try:
                    self.after(0, self._live_watch_failed, generation, str(exc))
                except tk.TclError:
                    stop_event.set()
            return
        if address is None:
            if not stop_event.is_set() and not self._closing:
                try:
                    self.after(
                        0,
                        self._live_watch_failed,
                        generation,
                        "No default gateway was found.",
                    )
                except tk.TclError:
                    stop_event.set()
            return
        samples: deque[float | None] = deque(maxlen=30)
        while not stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                result = ping_metrics(address, count=1)
            except (OSError, ValueError, RuntimeError) as exc:
                if not stop_event.is_set() and not self._closing:
                    try:
                        self.after(0, self._live_watch_failed, generation, str(exc))
                    except tk.TclError:
                        stop_event.set()
                return

            loss = float(result.get("packet_loss_pct", 100) or 0)
            raw_latency = result.get("avg_latency_ms")
            sample = (
                float(raw_latency)
                if raw_latency is not None and loss < 100
                else None
            )
            samples.append(sample)
            valid = [value for value in samples if value is not None]
            average = sum(valid) / len(valid) if valid else None
            maximum = max(valid) if valid else None
            loss_pct = sum(value is None for value in samples) / len(samples) * 100
            if not stop_event.is_set() and not self._closing:
                try:
                    self.after(
                        0,
                        self._update_live_watch,
                        generation,
                        address,
                        sample,
                        list(samples),
                        average,
                        maximum,
                        loss_pct,
                    )
                except tk.TclError:
                    stop_event.set()
                    return
            remaining = 1.5 - (time.monotonic() - cycle_started)
            if stop_event.wait(max(0.0, remaining)):
                return

    def _update_live_watch(
        self,
        generation: int,
        address: str,
        sample: float | None,
        samples: list[float | None],
        average: float | None,
        maximum: float | None,
        loss_pct: float,
    ) -> None:
        if generation != self._live_watch_generation or not self._live_watch_running:
            return
        self._live_samples = deque(samples, maxlen=30)
        self._update_live_chart(samples)
        metrics = {
            "average": (average, " ms"),
            "maximum": (maximum, " ms"),
            "loss": (loss_pct, "%"),
        }
        for key, (value, unit) in metrics.items():
            if value is None:
                text, color = "—", C["text_muted"]
            else:
                text = f"{value:.0f}{unit}" if unit == " ms" else f"{value:.1f}{unit}"
                color = (
                    C["bad_fg"]
                    if key == "loss" and value >= 10
                    else C["warn_fg"]
                    if (key == "loss" and value > 0)
                    or (key != "loss" and value >= WARN_LATENCY_MS)
                    else C["text"]
                )
            self.live_metric_values[key].configure(text=text, fg=color)
        last_check = f"{sample:.0f} ms" if sample is not None else "No response"
        self.ping_result.set(f"Watching {address} · last check: {last_check}")

    def _live_watch_failed(self, generation: int, error: str) -> None:
        if generation != self._live_watch_generation:
            return
        if self._live_watch_event is not None:
            self._live_watch_event.set()
        self._live_watch_running = False
        self.start_watch_button.configure(state=tk.NORMAL)
        self.stop_watch_button.configure(state=tk.DISABLED)
        self.ping_result.set(f"Live Watch stopped: {error}")
        self.status.set("Live Watch could not continue.")

    def start_port_scan(self) -> None:
        device = self._selected_device
        if device is None:
            messagebox.showinfo("Select a device", "Select a device row first.")
            return
        address = str(device.get("ip_address", ""))
        self.port_scan_button.configure(state=tk.DISABLED)
        self.status.set(f"Checking ports on {address}…")
        threading.Thread(
            target=self._port_worker,
            args=(address,),
            daemon=True,
        ).start()

    def _port_worker(self, address: str) -> None:
        try:
            ports = scan_ports(address)
            self.after(0, self._ports_found, address, ports)
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, self._port_scan_failed, str(exc))

    def _ports_found(self, address: str, ports: list[int]) -> None:
        for device in self.devices:
            if device.get("ip_address") == address:
                device["open_ports"] = ports
        self.action_plan = generate_action_plan(self.devices)
        self._refresh_devices()
        self._refresh_security()
        self._refresh_reports_page()
        self.port_scan_button.configure(state=tk.NORMAL if self._selected_device else tk.DISABLED)
        self.status.set(f"Open ports on {address}: {', '.join(map(str, ports)) or 'none'}")

    def _port_scan_failed(self, error: str) -> None:
        self.port_scan_button.configure(state=tk.NORMAL if self._selected_device else tk.DISABLED)
        self.status.set(f"Port scan failed: {error}")
        messagebox.showerror("Port scan failed", error)

    def _reports_page(self) -> tk.Frame:
        page = tk.Frame(self.page_host, bg=C["canvas"])
        content = self._scrollable_content(page)
        self._page_header(
            content,
            "Reports",
            "A concise health summary and the next actions worth taking.",
        )
        self.report_summary_host = tk.Frame(content, bg=C["canvas"])
        self.report_summary_host.pack(fill=tk.X, pady=(0, SP[3]))
        self.report_actions_card = Card(content, pad=SP[5])
        self.report_actions_card.pack(fill=tk.X, pady=(0, SP[3]))
        self.report_actions_body = self.report_actions_card.body
        tk.Label(
            self.report_actions_body,
            text="Top 3 things to do",
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, SP[2]))
        self.report_actions_list = tk.Frame(self.report_actions_body, bg=C["card"])
        self.report_actions_list.pack(fill=tk.X)

        history_card = Card(content, pad=SP[4])
        history_card.pack(fill=tk.X)
        tk.Label(
            history_card.body,
            text="Scan history",
            bg=C["card"],
            fg=C["text"],
            font=F_H3,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, SP[1]))
        self.report_selector = ttk.Combobox(history_card.body, state="readonly")
        self.report_selector.pack(fill=tk.X)
        self.report_selector.bind("<<ComboboxSelected>>", lambda event: self._refresh_reports_page())
        self.report_status = tk.Label(
            history_card.body,
            text=EMPTY_STATES["report"]["message"],
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        )
        self.report_status.pack(fill=tk.X, pady=(SP[2], 0))
        self._update_report_history()
        self._refresh_reports_page()
        return page

    def _refresh_reports_page(self) -> None:
        if not hasattr(self, "report_summary_host"):
            return
        for child in self.report_summary_host.winfo_children():
            child.destroy()

        plan = self.action_plan or {}
        health = plan.get("health", {})
        health = health if isinstance(health, dict) else {}
        label = str(health.get("label", "Not available"))
        score = health.get("score")
        if self.devices:
            title = {
                "Excellent": "Your network is in great shape.",
                "Good": "Your network is in good shape.",
                "Fair": "Your network could use a little attention.",
                "Needs Attention": "Your network needs attention.",
            }.get(label, "Your network summary")
            summary = (
                f"Health score: {score}/100. "
                "Review the priorities below to keep your connection reliable."
            )
            accent = (
                C["ok_solid"] if label in {"Excellent", "Good"}
                else C["warn_solid"] if label == "Fair"
                else C["bad_solid"]
            )
        else:
            title = EMPTY_STATES["report"]["title"]
            summary = EMPTY_STATES["report"]["message"]
            accent = C["border_strong"]

        card = Card(self.report_summary_host, accent=accent, pad=SP[5])
        card.pack(fill=tk.X)
        tk.Label(
            card.body,
            text="Executive Summary",
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL_STRONG,
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            card.body,
            text=title,
            bg=C["card"],
            fg=C["text"],
            font=F_H2,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(SP[1], SP[1]))
        tk.Label(
            card.body,
            text=summary,
            bg=C["card"],
            fg=C["text_secondary"],
            font=F_BODY,
            anchor=tk.W,
            justify=tk.LEFT,
        ).pack(fill=tk.X)

        stats = tk.Frame(card.body, bg=C["card"])
        stats.pack(fill=tk.X, pady=(SP[4], SP[3]))
        slow_count = sum(
            str(device.get("status", "")).lower() in {"slow", "unreachable"}
            for device in self.devices
        )
        recommendations = plan.get("recommendations", [])
        risks_count = sum(
            str(item.get("severity", "")).lower() in {"high", "medium"}
            for item in recommendations
            if isinstance(item, dict)
        ) if isinstance(recommendations, list) else 0
        values = (
            (str(len(self.devices)), "Devices found"),
            (str(slow_count), "Slow devices"),
            (str(risks_count), "Risks found"),
        )
        for index, (value, caption) in enumerate(values):
            stat = tk.Frame(stats, bg=C["card"])
            stat.pack(side=tk.LEFT, fill=tk.X, expand=True)
            tk.Label(
                stat,
                text=value,
                bg=C["card"],
                fg=C["text"],
                font=F_METRIC,
                anchor=tk.W,
            ).pack(anchor=tk.W)
            tk.Label(
                stat,
                text=caption,
                bg=C["card"],
                fg=C["text_muted"],
                font=F_SMALL,
                anchor=tk.W,
            ).pack(anchor=tk.W)
            if index < len(values) - 1:
                tk.Frame(stats, bg=C["divider"], width=1).pack(
                    side=tk.LEFT,
                    fill=tk.Y,
                    padx=SP[3],
                )
        timestamp = getattr(self, "_last_scan_timestamp", None)
        tk.Label(
            card.body,
            text=f"Last scan: {timestamp or 'Not yet scanned'}",
            bg=C["card"],
            fg=C["text_muted"],
            font=F_SMALL,
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, SP[3]))

        buttons = tk.Frame(card.body, bg=C["card"])
        buttons.pack(fill=tk.X)
        ttk.Button(
            buttons,
            text=BUTTONS["export_pdf"],
            style="Primary.TButton",
            command=lambda: self.export_report("pdf"),
        ).pack(side=tk.LEFT, padx=(0, SP[2]))
        ttk.Button(
            buttons,
            text=BUTTONS["export_html"],
            style="Secondary.TButton",
            command=lambda: self.export_report("html"),
        ).pack(side=tk.LEFT, padx=(0, SP[2]))
        self.copy_summary_button = ttk.Button(
            buttons,
            text="Copy Summary for Tech Support",
            style="Secondary.TButton",
            command=self.copy_support_summary,
        )
        self.copy_summary_button.pack(side=tk.LEFT)
        self._refresh_priority_actions()

    def _refresh_priority_actions(self) -> None:
        for child in self.report_actions_list.winfo_children():
            child.destroy()
        plan = self.action_plan or {}
        actions = plan.get("top_actions", [])
        if not isinstance(actions, (list, tuple)):
            actions = []
        recommendations = plan.get("recommendations", [])
        recommendations = recommendations if isinstance(recommendations, list) else []
        if not actions:
            empty = EMPTY_STATES["top_actions_clear"]
            tk.Label(
                self.report_actions_list,
                text=f"{empty['title']}\n{empty['message']}",
                bg=C["card"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
                justify=tk.LEFT,
            ).pack(fill=tk.X, pady=SP[2])
            return

        for index, action in enumerate(actions[:3], start=1):
            action_text = str(action)
            recommendation = next(
                (
                    item for item in recommendations
                    if isinstance(item, dict) and item.get("fix_step") == action_text
                ),
                {},
            )
            row = tk.Frame(self.report_actions_list, bg=C["card"])
            row.pack(fill=tk.X, pady=SP[2])
            number = tk.Canvas(
                row,
                width=dp(28, self),
                height=dp(28, self),
                bg=C["card"],
                highlightthickness=0,
            )
            number.pack(side=tk.LEFT, padx=(0, SP[2]), anchor=tk.N)
            title = tk.Label(
                row,
                text=action_text,
                bg=C["card"],
                fg=C["text"],
                font=F_BODY_STRONG,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=dp(650, self),
            )
            title.pack(side=tk.LEFT, fill=tk.X, expand=True)
            reason = str(recommendation.get("explanation", ""))
            detail = tk.Frame(row, bg=C["card"])
            detail.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=SP[2])
            tk.Label(
                detail,
                text=reason,
                bg=C["card"],
                fg=C["text_muted"],
                font=F_SMALL,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=dp(360, self),
            ).pack(fill=tk.X)
            effort = "About 1 min" if "restart" in action_text.lower() else (
                "About 2 min" if any(word in action_text.lower() for word in ("turn off", "enable", "disable"))
                else "About 5 min"
            )
            pill(row, effort, "neutral", glyph=False).pack(side=tk.LEFT, padx=SP[2])
            checked = tk.BooleanVar(value=action_text in self._checked_actions)
            checkbox = ttk.Checkbutton(
                row,
                variable=checked,
                style="TCheckbutton",
                command=lambda text=action_text, var=checked, cv=number, label=title, number_text=index: (
                    self._toggle_report_action(text, var, cv, label, number_text)
                ),
            )
            checkbox.pack(side=tk.RIGHT, padx=(SP[2], 0))
            self._draw_action_number(number, index, checked.get())
            if checked.get():
                title.configure(
                    fg=C["text_muted"],
                    font=("Segoe UI Semibold", 10, "overstrike"),
                )
            if index < min(len(actions), 3):
                tk.Frame(
                    self.report_actions_list,
                    bg=C["divider"],
                    height=1,
                ).pack(fill=tk.X, pady=(SP[1], 0))

    def _draw_action_number(self, canvas: tk.Canvas, index: int, checked: bool) -> None:
        canvas.delete("all")
        color_bg = C["ok_bg"] if checked else C["primary_soft"]
        color_fg = C["ok_fg"] if checked else C["link"]
        center = dp(14, self)
        canvas.create_oval(
            1,
            1,
            dp(27, self),
            dp(27, self),
            fill=color_bg,
            outline=color_bg,
        )
        canvas.create_text(
            center,
            center,
            text="✓" if checked else str(index),
            fill=color_fg,
            font=F_SMALL_STRONG,
        )

    def _toggle_report_action(
        self,
        action: str,
        value: tk.BooleanVar,
        canvas: tk.Canvas,
        title: tk.Label,
        index: int,
    ) -> None:
        checked = value.get()
        if checked:
            self._checked_actions.add(action)
            title.configure(
                fg=C["text_muted"],
                font=("Segoe UI Semibold", 10, "overstrike"),
            )
        else:
            self._checked_actions.discard(action)
            title.configure(fg=C["text"], font=F_BODY_STRONG)
        self._draw_action_number(canvas, index, checked)

    def _update_report_history(self) -> None:
        if not hasattr(self, "report_selector"):
            return
        self.report_history = self.database.scan_history()
        self.report_selector.configure(
            values=[
                f"{scan.get('timestamp', 'Unknown')} - {scan.get('subnet', 'Unknown')}"
                for scan in self.report_history
            ]
        )
        if self.report_history:
            self.report_selector.current(0)

    def _report_snapshot(
        self,
    ) -> tuple[
        list[dict[str, object]],
        dict[str, object],
        dict[str, object],
        dict[str, object] | None,
    ]:
        selected = self.report_selector.current()
        scan = self.report_history[selected] if selected >= 0 else None
        devices = [
            dict(device)
            for device in (scan["devices"] if scan else self.devices)
        ]
        metadata = dict(scan or {})
        network_info = (
            {
                "ip_address": self.network_info.ip_address,
                "subnet": self.network_info.subnet,
            }
            if self.network_info
            else {}
        )
        return devices, metadata, network_info, self.troubleshoot_result

    def export_report(self, report_format: str = "html") -> None:
        if report_format not in {"html", "pdf"}:
            raise ValueError(f"Unsupported report format: {report_format}")
        filetypes = (
            [("PDF", "*.pdf")]
            if report_format == "pdf"
            else [("HTML", "*.html")]
        )
        destination = filedialog.asksaveasfilename(
            defaultextension=f".{report_format}",
            initialfile=default_report_filename(report_format),
            filetypes=filetypes,
        )
        if not destination:
            return
        self.report_status.configure(text="Preparing the report…")
        threading.Thread(
            target=self._report_worker,
            args=(report_format, destination, *self._report_snapshot()),
            daemon=True,
        ).start()

    def _report_worker(
        self,
        report_format: str,
        destination: str,
        devices: list[dict[str, object]],
        metadata: dict[str, object],
        network_info: dict[str, object],
        troubleshoot_result: dict[str, object] | None,
    ) -> None:
        try:
            stats = calculate_statistics(devices)
            action_plan = generate_action_plan(devices)
            if report_format == "pdf":
                generate_pdf_report(
                    devices,
                    destination,
                    network_info=network_info,
                    ping_results=stats,
                    recommendations=security_recommendations(devices),
                    scan_metadata=metadata,
                    action_plan=action_plan,
                    troubleshoot_result=troubleshoot_result,
                )
            else:
                generate_html_report(
                    devices,
                    destination,
                    network_info=network_info,
                    ping_results=stats,
                    recommendations=security_recommendations(devices),
                    scan_metadata=metadata,
                    action_plan=action_plan,
                    troubleshoot_result=troubleshoot_result,
                )
            if not self._closing:
                try:
                    self.after(0, self._report_complete, destination, report_format)
                except tk.TclError:
                    return
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            if not self._closing:
                try:
                    self.after(0, self._report_failed, str(exc))
                except tk.TclError:
                    return

    def _report_complete(self, destination: str, report_format: str) -> None:
        self.report_status.configure(text=f"{report_format.upper()} report saved to {destination}")
        self.status.set("Report exported.")

    def _report_failed(self, error: str) -> None:
        self.report_status.configure(text=ERROR_MESSAGES["export_failed"])
        self.status.set("Report export failed.")
        messagebox.showerror("Report export failed", error)

    def copy_support_summary(self) -> None:
        devices, metadata, network_info, troubleshoot_result = self._report_snapshot()
        plan = generate_action_plan(devices)
        scan_data = {
            **metadata,
            "devices": devices,
            "network_info": network_info,
        }
        threading.Thread(
            target=self._copy_summary_worker,
            args=(scan_data, plan, troubleshoot_result or {}),
            daemon=True,
        ).start()
        self.report_status.configure(text="Preparing support summary…")

    def _copy_summary_worker(
        self,
        scan_data: dict[str, object],
        action_plan: dict[str, object],
        troubleshoot_result: dict[str, object],
    ) -> None:
        try:
            summary = format_support_summary(
                scan_data,
                action_plan,
                troubleshoot_result=troubleshoot_result,
            )
            if not self._closing:
                try:
                    self.after(0, self._copy_summary_complete, summary)
                except tk.TclError:
                    return
        except (OSError, ValueError, RuntimeError) as exc:
            if not self._closing:
                try:
                    self.after(0, self._copy_summary_failed, str(exc))
                except tk.TclError:
                    return

    def _copy_summary_complete(self, summary: str) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(summary)
        except tk.TclError as exc:
            self._copy_summary_failed(str(exc))
            return
        self._copy_previous_status = self.status.get()
        self.report_status.configure(text="Support summary copied to the clipboard.")
        self.status.set(LOADING_MESSAGES["copied"])
        self.copy_summary_button.configure(text=LOADING_MESSAGES["copied"])
        if self._copy_toast_after is not None:
            self.after_cancel(self._copy_toast_after)
        duration = DISPLAY_DURATIONS_SECONDS["copied"] * 1000
        self._copy_toast_after = self.after(duration, self._reset_copy_toast)

    def _reset_copy_toast(self) -> None:
        self.copy_summary_button.configure(text="Copy Summary for Tech Support")
        self.status.set(self._copy_previous_status)
        self._copy_toast_after = None

    def _copy_summary_failed(self, error: str) -> None:
        self.report_status.configure(text="The support summary could not be copied.")
        self.status.set("Copy summary failed.")
        messagebox.showerror("Copy summary failed", error)

    def _security_page(self) -> tk.Frame:
        page = tk.Frame(self.page_host, bg=C["canvas"])
        content = self._scrollable_content(page)
        self._page_header(
            content,
            "Security",
            "Plain-English recommendations based on the devices we checked.",
        )
        self.security_new_host = tk.Frame(content, bg=C["canvas"])
        self.security_new_host.pack(fill=tk.X, pady=(0, SP[3]))
        self.security_risk_summary = tk.Frame(content, bg=C["canvas"])
        self.security_risk_summary.pack(fill=tk.X, pady=(0, SP[3]))
        self.security_findings_host = tk.Frame(content, bg=C["canvas"])
        self.security_findings_host.pack(fill=tk.X)
        self._refresh_security()
        return page

    def _refresh_security(self) -> None:
        if not hasattr(self, "security_findings_host"):
            return
        new_devices = [device for device in self.devices if device.get("is_new")]
        for child in self.security_new_host.winfo_children():
            child.destroy()
        new_card = Card(
            self.security_new_host,
            accent=C["warn_solid"] if new_devices else C["ok_solid"],
            pad=SP[4],
        )
        new_card.pack(fill=tk.X)
        tk.Label(
            new_card.body,
            text="New Devices Detected" if new_devices else "No new devices detected",
            bg=C["card"],
            fg=C["warn_fg"] if new_devices else C["ok_fg"],
            font=F_H2,
            anchor=tk.W,
        ).pack(fill=tk.X)
        if new_devices:
            tk.Label(
                new_card.body,
                text="Check that these devices belong on your network.",
                bg=C["card"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(SP[1], SP[2]))
            for device in new_devices:
                identity = str(
                    device.get("nickname") or device.get("hostname") or "Unknown device"
                )
                tk.Label(
                    new_card.body,
                    text=f"• {identity} · {device.get('ip_address', 'Unknown IP')}",
                    bg=C["card"],
                    fg=C["text_secondary"],
                    font=F_BODY,
                    anchor=tk.W,
                ).pack(fill=tk.X)
        else:
            tk.Label(
                new_card.body,
                text="We didn't find any devices outside your known-device list.",
                bg=C["card"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(SP[1], 0))

        plan = self.action_plan or (
            generate_action_plan(self.devices) if self.devices else {}
        )
        recommendations = plan.get("recommendations", [])
        recommendations = [
            item for item in recommendations if isinstance(item, dict)
        ] if isinstance(recommendations, list) else []
        severity_order = {"high": 0, "medium": 1, "info": 2}
        recommendations.sort(
            key=lambda item: severity_order.get(
                str(item.get("severity", "Info")).lower(),
                3,
            )
        )
        for child in self.security_risk_summary.winfo_children():
            child.destroy()
        counts = {
            severity: sum(
                str(item.get("severity", "")).lower() == severity.lower()
                for item in recommendations
            )
            for severity in ("High", "Medium", "Info")
        }
        for severity, kind in (("High", "bad"), ("Medium", "warn"), ("Info", "info")):
            pill(
                self.security_risk_summary,
                f"{counts[severity]} {severity}",
                kind,
            ).pack(side=tk.LEFT, padx=(0, SP[2]))

        for child in self.security_findings_host.winfo_children():
            child.destroy()
        if not recommendations:
            tk.Label(
                self.security_findings_host,
                text=EMPTY_STATES["security_clear"]["message"],
                bg=C["canvas"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=SP[3])
            return

        device_by_ip = {
            str(device.get("ip_address", "")): device
            for device in self.devices
        }
        for finding in recommendations:
            severity = str(finding.get("severity", "Info")).title()
            level = severity.lower()
            kind = "bad" if level == "high" else "warn" if level == "medium" else "info"
            accent = (
                C["bad_solid"] if level == "high"
                else C["warn_solid"] if level == "medium"
                else C["info_solid"]
            )
            padding = SP[4] if level == "info" else SP[5]
            card = Card(
                self.security_findings_host,
                accent=accent,
                pad=padding,
            )
            card.pack(fill=tk.X, pady=(0, SP[3]))
            body = card.body
            header = tk.Frame(body, bg=C["card"])
            header.pack(fill=tk.X)
            if finding.get("port") is not None:
                tk.Label(
                    header,
                    text=str(finding["port"]),
                    bg=C["card"],
                    fg=C["text"],
                    font=F_METRIC,
                ).pack(side=tk.LEFT, padx=(0, SP[2]))
            tk.Label(
                header,
                text=str(finding.get("title", "Network finding")),
                bg=C["card"],
                fg=C["text"],
                font=F_H3,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=dp(650, self),
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)
            pill(
                header,
                RISK_LABELS.get(level, RISK_LABELS["info"]),
                kind,
            ).pack(side=tk.RIGHT, padx=(SP[2], 0))

            address = str(finding.get("ip_address", ""))
            device = device_by_ip.get(address, {})
            name = str(
                device.get("nickname") or device.get("hostname") or address
            )
            if address:
                tk.Label(
                    body,
                    text=f"On: {name} ({address})",
                    bg=C["card"],
                    fg=C["text_muted"],
                    font=F_SMALL,
                    anchor=tk.W,
                ).pack(fill=tk.X, pady=(SP[1], SP[2]))
            tk.Label(
                body,
                text="What this means",
                bg=C["card"],
                fg=C["text_muted"],
                font=F_SMALL_STRONG,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(SP[1], 0))
            tk.Label(
                body,
                text=str(finding.get("explanation") or RISK_MEANINGS.get(level, "")),
                bg=C["card"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=dp(700, self),
            ).pack(fill=tk.X)
            tk.Label(
                body,
                text="How to fix it",
                bg=C["card"],
                fg=C["text_muted"],
                font=F_SMALL_STRONG,
                anchor=tk.W,
            ).pack(fill=tk.X, pady=(SP[2], 0))
            fix = finding.get("fix_step") or (
                "Nothing to do unless you don't recognize this device."
            )
            tk.Label(
                body,
                text=str(fix),
                bg=C["card"],
                fg=C["text_secondary"],
                font=F_BODY,
                anchor=tk.W,
                justify=tk.LEFT,
                wraplength=dp(700, self),
            ).pack(fill=tk.X)

    def _on_close(self) -> None:
        self._closing = True
        if self._scan_cancel is not None:
            self._scan_cancel.set()
        if self._live_watch_event is not None:
            self._live_watch_event.set()
        self._live_watch_running = False
        self._live_watch_generation += 1
        if self._trouble_animation_after is not None:
            self.after_cancel(self._trouble_animation_after)
            self._trouble_animation_after = None
        if self._copy_toast_after is not None:
            self.after_cancel(self._copy_toast_after)
            self._copy_toast_after = None
        self.destroy()
