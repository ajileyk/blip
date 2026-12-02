"""Tkinter and Matplotlib presentation helpers for BLIP."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import matplotlib as mpl
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from .copy import BUTTONS, HELP_ITEMS, HELP_MODAL_INTRO, HELP_MODAL_TITLE
from .theme import C

F_BODY = ("Segoe UI", 10)
F_BODY_STRONG = ("Segoe UI Semibold", 10)
F_SMALL = ("Segoe UI", 9)
F_SMALL_STRONG = ("Segoe UI Semibold", 9)
F_H1 = ("Segoe UI Semibold", 20)
F_H2 = ("Segoe UI Semibold", 14)
F_H3 = ("Segoe UI Semibold", 11)
F_METRIC = ("Segoe UI Semibold", 22)
F_DISPLAY = ("Segoe UI Semibold", 40)
WARN_LATENCY_MS = 100

PILL = {
    "ok": {
        "glyph": "●",
        "fg": C["ok_fg"],
        "bg": C["ok_bg"],
        "border": C["ok_border"],
    },
    "warn": {
        "glyph": "▲",
        "fg": C["warn_fg"],
        "bg": C["warn_bg"],
        "border": C["warn_border"],
    },
    "bad": {
        "glyph": "✕",
        "fg": C["bad_fg"],
        "bg": C["bad_bg"],
        "border": C["bad_border"],
    },
    "info": {
        "glyph": "ⓘ",
        "fg": C["info_fg"],
        "bg": C["info_bg"],
        "border": C["info_border"],
    },
    "neutral": {
        "glyph": "",
        "fg": C["neutral_fg"],
        "bg": C["neutral_bg"],
        "border": C["neutral_border"],
    },
}

mpl.rcParams["font.family"] = "sans-serif"
mpl.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
mpl.rcParams["axes.unicode_minus"] = False


def dp(n: int | float, widget: tk.Misc) -> int:
    """Scale a 96-dpi pixel value to the display hosting ``widget``."""
    return round(n * widget.winfo_fpixels("1i") / 96)


def _btn(
    style: ttk.Style,
    name: str,
    bg: str,
    fg: str,
    border: str,
    hover_bg: str,
    hover_border: str,
    pressed_bg: str,
    disabled_bg: str,
    disabled_fg: str,
    disabled_border: str | None = None,
    widget: tk.Misc | None = None,
) -> None:
    scale = (lambda value: dp(value, widget)) if widget is not None else int
    style.configure(
        name,
        background=bg,
        foreground=fg,
        bordercolor=border,
        lightcolor=border,
        darkcolor=border,
        font=F_BODY_STRONG,
        padding=(scale(16), scale(8)),
        relief="flat",
        borderwidth=1,
        focuscolor=C["primary"],
    )
    style.map(
        name,
        background=[
            ("disabled", disabled_bg),
            ("pressed", pressed_bg),
            ("active", hover_bg),
        ],
        foreground=[("disabled", disabled_fg)],
        bordercolor=[
            ("disabled", disabled_border or disabled_bg),
            ("pressed", pressed_bg),
            ("active", hover_border),
        ],
        lightcolor=[
            ("disabled", disabled_border or disabled_bg),
            ("pressed", pressed_bg),
            ("active", hover_border),
        ],
        darkcolor=[
            ("disabled", disabled_border or disabled_bg),
            ("pressed", pressed_bg),
            ("active", hover_border),
        ],
    )


def _buttons(style: ttk.Style, widget: tk.Misc) -> None:
    _btn(
        style,
        "Primary.TButton",
        C["primary"],
        C["text_on_primary"],
        C["primary"],
        C["primary_hover"],
        C["primary_hover"],
        C["primary_pressed"],
        C["primary_disabled"],
        C["text_on_primary"],
        widget=widget,
    )
    _btn(
        style,
        "Secondary.TButton",
        C["card"],
        C["text"],
        C["border_strong"],
        C["secondary_hover_bg"],
        C["secondary_hover_border"],
        C["secondary_pressed_bg"],
        C["card"],
        C["text_disabled"],
        C["border"],
        widget,
    )
    _btn(
        style,
        "Ghost.TButton",
        C["card"],
        C["link"],
        C["card"],
        C["row_hover"],
        C["row_hover"],
        C["row_selected"],
        C["card"],
        C["text_disabled"],
        widget=widget,
    )
    _btn(
        style,
        "Danger.TButton",
        C["bad_solid"],
        C["text_on_primary"],
        C["bad_solid"],
        C["bad_fg"],
        C["bad_fg"],
        C["bad_fg"],
        C["bad_border"],
        C["text_on_primary"],
        widget=widget,
    )


def _inputs(style: ttk.Style, widget: tk.Misc) -> None:
    padding = (dp(10, widget), dp(8, widget))
    style.configure(
        "TEntry",
        fieldbackground=C["card"],
        foreground=C["text"],
        bordercolor=C["border_strong"],
        lightcolor=C["border_strong"],
        darkcolor=C["border_strong"],
        padding=padding,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", C["primary"])],
        lightcolor=[("focus", C["primary"])],
        darkcolor=[("focus", C["primary"])],
    )
    style.configure(
        "TCheckbutton",
        background=C["card"],
        foreground=C["text"],
        font=F_BODY,
        focuscolor=C["card"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", C["card"])],
        foreground=[("disabled", C["text_disabled"])],
    )


def _progress(style: ttk.Style, widget: tk.Misc) -> None:
    style.configure(
        "Blip.Horizontal.TProgressbar",
        troughcolor=C["track"],
        background=C["primary"],
        bordercolor=C["track"],
        lightcolor=C["primary"],
        darkcolor=C["primary"],
        thickness=dp(8, widget),
    )


def _scrollbar(style: ttk.Style, widget: tk.Misc) -> None:
    style.layout(
        "Vertical.TScrollbar",
        [
            (
                "Vertical.Scrollbar.trough",
                {
                    "sticky": "ns",
                    "children": [
                        (
                            "Vertical.Scrollbar.thumb",
                            {"expand": "1", "sticky": "nswe"},
                        )
                    ],
                },
            )
        ],
    )
    style.configure(
        "Vertical.TScrollbar",
        background=C["border_strong"],
        troughcolor=C["canvas"],
        bordercolor=C["canvas"],
        lightcolor=C["border_strong"],
        darkcolor=C["border_strong"],
        width=dp(10, widget),
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", C["text_disabled"])],
    )


def _treeview(style: ttk.Style, widget: tk.Misc) -> None:
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure(
        "Treeview",
        background=C["card"],
        fieldbackground=C["card"],
        foreground=C["text"],
        font=F_BODY,
        rowheight=dp(44, widget),
        borderwidth=0,
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", C["row_selected"])],
        foreground=[("selected", C["text"])],
    )
    style.configure(
        "Treeview.Heading",
        background=C["card_inset"],
        foreground=C["text_muted"],
        font=F_SMALL_STRONG,
        relief="flat",
        borderwidth=0,
        padding=(dp(16, widget), dp(10, widget)),
        bordercolor=C["border"],
        lightcolor=C["card_inset"],
        darkcolor=C["card_inset"],
    )
    style.map("Treeview.Heading", background=[("active", C["row_hover"])])


def apply_blip_theme(root: tk.Tk) -> ttk.Style:
    """Apply the shared BLIP ttk styles to a Tk root."""
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=C["canvas"])
    root.option_add("*Font", F_BODY)
    style.configure(
        ".",
        background=C["canvas"],
        foreground=C["text"],
        font=F_BODY,
        bordercolor=C["border"],
        lightcolor=C["border"],
        darkcolor=C["border"],
        troughcolor=C["track"],
        focuscolor=C["primary"],
        relief="flat",
    )
    style.configure("TFrame", background=C["canvas"])
    style.configure("Card.TFrame", background=C["card"])
    style.configure("Inset.TFrame", background=C["card_inset"])
    style.configure("Sidebar.TFrame", background=C["sidebar_bg"])
    style.configure(
        "TLabel",
        background=C["canvas"],
        foreground=C["text_secondary"],
        font=F_BODY,
    )
    style.configure("Card.TLabel", background=C["card"])
    style.configure("Inset.TLabel", background=C["card_inset"])
    style.configure("H1.TLabel", font=F_H1, foreground=C["text"])
    style.configure(
        "H2.TLabel",
        background=C["card"],
        font=F_H2,
        foreground=C["text"],
    )
    style.configure(
        "H3.TLabel",
        background=C["card"],
        font=F_H3,
        foreground=C["text"],
    )
    style.configure(
        "Muted.TLabel",
        background=C["card"],
        font=F_SMALL,
        foreground=C["text_muted"],
    )
    style.configure(
        "Metric.TLabel",
        background=C["card_inset"],
        font=F_METRIC,
        foreground=C["text"],
    )
    style.configure(
        "Link.TLabel",
        background=C["card"],
        font=F_BODY_STRONG,
        foreground=C["link"],
    )
    _buttons(style, root)
    _inputs(style, root)
    _progress(style, root)
    _scrollbar(style, root)
    _treeview(style, root)
    return style


class Card(tk.Frame):
    """White card with a one-pixel border and a subtle bottom lift."""

    def __init__(
        self,
        parent: tk.Misc,
        accent: str | None = None,
        pad: int = 20,
        bg: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=C["border"],
            bd=0,
            highlightthickness=0,
        )
        background = bg or C["card"]
        inner = tk.Frame(self, bg=background, bd=0, highlightthickness=0)
        inner.pack(
            fill=tk.BOTH,
            expand=True,
            padx=dp(1, parent),
            pady=(dp(1, parent), dp(2, parent)),
        )
        if accent:
            tk.Frame(inner, bg=accent, width=dp(4, parent), bd=0).pack(
                side=tk.LEFT,
                fill=tk.Y,
            )
        self.body = tk.Frame(inner, bg=background, bd=0, highlightthickness=0)
        self.body.pack(
            fill=tk.BOTH,
            expand=True,
            padx=dp(pad, parent),
            pady=dp(pad, parent),
        )


def pill(
    parent: tk.Misc,
    text: str,
    kind: str = "ok",
    glyph: bool = True,
) -> tk.Label:
    """Create a tinted semantic label pill."""
    token = PILL[kind]
    label = f"{token['glyph']}  {text}" if glyph and token["glyph"] else text
    return tk.Label(
        parent,
        text=label,
        bg=token["bg"],
        fg=token["fg"],
        font=F_SMALL_STRONG,
        padx=dp(10, parent),
        pady=dp(2, parent),
        bd=0,
        highlightthickness=dp(1, parent),
        highlightbackground=token["border"],
    )


def new_badge(parent: tk.Misc) -> tk.Label:
    """Create the solid primary NEW device badge."""
    return tk.Label(
        parent,
        text="NEW",
        bg=C["primary"],
        fg=C["text_on_primary"],
        font=F_SMALL_STRONG,
        padx=dp(6, parent),
        pady=dp(1, parent),
        bd=0,
    )


def draw_score_ring(
    canvas: tk.Canvas,
    score: int | None,
    size: int = 176,
    thick: int = 14,
) -> None:
    """Draw the score ring, or an empty track when no score is available."""
    canvas.delete("all")
    pad = thick // 2 + 2
    box = (pad, pad, size - pad, size - pad)
    canvas.create_oval(*box, outline=C["track"], width=thick)
    if score is None:
        canvas.create_text(
            size / 2,
            size / 2,
            text="—",
            font=F_DISPLAY,
            fill=C["text_muted"],
        )
        return
    score = max(0, min(100, score))
    color = (
        C["ok_solid"]
        if score >= 70
        else C["warn_solid"]
        if score >= 50
        else C["bad_solid"]
    )
    canvas.create_arc(
        *box,
        start=90,
        extent=-359.9 * score / 100,
        style="arc",
        outline=color,
        width=thick,
    )
    canvas.create_text(
        size / 2,
        size / 2 - 8,
        text=str(score),
        font=F_DISPLAY,
        fill=C["text"],
    )
    canvas.create_text(
        size / 2,
        size / 2 + 28,
        text="out of 100",
        font=F_SMALL,
        fill=C["text_muted"],
    )


def open_help_modal(parent: tk.Misc) -> tk.Toplevel:
    """Show the shared metric glossary in a centered, keyboard-dismissible modal."""
    width = dp(560, parent)
    height = dp(600, parent)
    win = tk.Toplevel(parent, bg=C["border"])
    win.title(HELP_MODAL_TITLE)
    win.transient(parent)
    win.resizable(False, False)
    parent.update_idletasks()
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
    y = parent.winfo_rooty() + dp(80, parent)
    win.geometry(f"{width}x{height}+{x}+{y}")
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    win.bind("<Escape>", lambda event: event.widget.destroy())

    inner = tk.Frame(win, bg=C["card"], bd=0, highlightthickness=0)
    inner.pack(fill=tk.BOTH, expand=True, padx=dp(1, parent), pady=dp(1, parent))
    content = tk.Frame(inner, bg=C["card"])
    content.pack(fill=tk.BOTH, expand=True, padx=dp(24, parent), pady=dp(24, parent))
    tk.Label(
        content,
        text=HELP_MODAL_TITLE,
        bg=C["card"],
        fg=C["text"],
        font=F_H2,
        anchor="w",
    ).pack(fill=tk.X)
    tk.Label(
        content,
        text=HELP_MODAL_INTRO,
        bg=C["card"],
        fg=C["text_muted"],
        font=F_SMALL,
        anchor="w",
    ).pack(fill=tk.X, pady=(dp(4, parent), dp(16, parent)))

    for index, (term, explanation, good_range) in enumerate(HELP_ITEMS):
        tk.Label(
            content,
            text=term,
            bg=C["card"],
            fg=C["text"],
            font=F_H3,
            anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            content,
            text=explanation,
            bg=C["card"],
            fg=C["text_secondary"],
            font=F_BODY,
            anchor="w",
            justify=tk.LEFT,
            wraplength=dp(480, parent),
        ).pack(fill=tk.X, pady=(dp(2, parent), 0))
        pill(content, good_range, "neutral", glyph=False).pack(
            anchor=tk.W,
            pady=(dp(4, parent), dp(8, parent)),
        )
        if index < len(HELP_ITEMS) - 1:
            tk.Frame(content, bg=C["divider"], height=dp(1, parent)).pack(
                fill=tk.X,
                pady=(0, dp(8, parent)),
            )

    footer = tk.Frame(content, bg=C["card"])
    footer.pack(fill=tk.X, side=tk.BOTTOM, pady=(dp(12, parent), 0))
    button = ttk.Button(
        footer,
        text=BUTTONS["got_it"],
        style="Primary.TButton",
        command=win.destroy,
    )
    button.pack(side=tk.RIGHT)
    win.grab_set()
    button.focus_set()
    return win


def style_axes(ax: Axes) -> None:
    """Apply the shared BLIP chart appearance to Matplotlib axes."""
    ax.set_facecolor(C["card"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(C["border_strong"])
    ax.spines["bottom"].set_linewidth(1.0)
    ax.grid(
        axis="y",
        linestyle=(0, (4, 4)),
        linewidth=0.8,
        color=C["border"],
    )
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(
        axis="both",
        colors=C["text_muted"],
        labelsize=9,
        length=0,
        pad=8,
    )
    ax.margins(x=0.01)


def make_figure(
    width_in: float = 7.2,
    height_in: float = 3.0,
    dpi: int = 100,
) -> tuple[Figure, Axes]:
    """Create a styled object-oriented Matplotlib figure and its axes."""
    figure = Figure(
        figsize=(width_in, height_in),
        dpi=dpi,
        facecolor=C["card"],
    )
    axes = figure.add_subplot(111)
    style_axes(axes)
    figure.subplots_adjust(left=0.07, right=0.97, top=0.92, bottom=0.14)
    return figure, axes


def plot_latency(ax: Axes, samples: list[float | None]) -> None:
    """Plot at most 30 recent latency samples, with gaps for lost pings."""
    samples = samples[-30:]
    y = np.array([np.nan if value is None else value for value in samples], dtype=float)
    x = np.arange(30 - len(y), 30)
    ax.clear()
    style_axes(ax)
    ax.fill_between(x, y, 0, color=C["primary"], alpha=0.08, linewidth=0)
    ax.plot(x, y, color=C["primary"], linewidth=2.2, solid_capstyle="round")
    valid = np.where(~np.isnan(y))[0]
    if valid.size:
        newest = valid[-1]
        ax.plot(
            x[newest],
            y[newest],
            "o",
            markersize=7,
            markerfacecolor=C["card"],
            markeredgecolor=C["primary"],
            markeredgewidth=2,
        )
    lost = np.where(np.isnan(y))[0]
    ax.plot(
        x[lost],
        np.zeros_like(lost),
        marker="x",
        linestyle="none",
        color=C["bad_solid"],
        markersize=6,
        markeredgewidth=1.6,
    )
    ax.axhline(
        WARN_LATENCY_MS,
        color=C["warn_solid"],
        linewidth=1.2,
        linestyle=(0, (5, 4)),
    )
    ax.text(
        0.995,
        WARN_LATENCY_MS,
        " Slow above 100 ms",
        transform=ax.get_yaxis_transform(),
        ha="right",
        va="bottom",
        fontsize=9,
        color=C["warn_fg"],
    )
    maximum = float(np.nanmax(y)) if np.isfinite(y).any() else 0.0
    ax.set_ylim(0, max(150, maximum * 1.25))
    ax.set_xlim(0, 29)
    ax.set_xticks(
        (0, 10, 20, 29),
        ("30s ago", "20s ago", "10s ago", "Now"),
    )
    ax.set_ylabel("")
    ax.yaxis.set_major_formatter(FuncFormatter(_format_latency_tick))


def _format_latency_tick(value: float, position: int) -> str:
    _ = position
    return f"{int(value)} ms"
