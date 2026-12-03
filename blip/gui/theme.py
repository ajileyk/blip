def hex_to_rgb(h: str) -> tuple[int, int, int]:
    """Convert a six-digit hex color to an RGB tuple."""
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


C = {
    "sidebar_bg": "#ECECEF",
    "sidebar_hover": "#E2E2E6",
    "sidebar_active": "#007AFF",
    "sidebar_divider": "#E2E2E6",
    "sidebar_text": "#1C1C1E",
    "sidebar_text_dim": "#6E6E73",
    "sidebar_accent": "#007AFF",
    "canvas": "#F5F5F7",
    "card": "#FFFFFF",
    "card_inset": "#F9F9FB",
    "row_alt": "#F9F9FB",
    "row_hover": "#F3F3F6",
    "row_selected": "#EBF4FF",
    "track": "#E2E2E6",
    "border": "#E2E2E6",
    "border_strong": "#D1D1D6",
    "divider": "#E2E2E6",
    "text": "#1C1C1E",
    "text_secondary": "#6E6E73",
    "text_muted": "#98989D",
    "text_disabled": "#AEAEB2",
    "text_on_primary": "#FFFFFF",
    "link": "#007AFF",
    "primary": "#007AFF",
    "primary_hover": "#0066D6",
    "primary_pressed": "#0055B8",
    "primary_disabled": "#B8D7FF",
    "primary_soft": "#EBF4FF",
    "primary_soft_border": "#D1E4FF",
    "secondary_hover_bg": "#F3F3F6",
    "secondary_hover_border": "#D1D1D6",
    "secondary_pressed_bg": "#EBF4FF",
    "ok_fg": "#1E8E3E",
    "ok_bg": "#EAF8EE",
    "ok_border": "#C6EBD0",
    "ok_solid": "#34C759",
    "warn_fg": "#B25000",
    "warn_bg": "#FFF4E5",
    "warn_border": "#F5DDBD",
    "warn_solid": "#FF9500",
    "bad_fg": "#D70015",
    "bad_bg": "#FFECEB",
    "bad_border": "#F4C8C5",
    "bad_solid": "#FF3B30",
    "info_fg": "#0062CC",
    "info_bg": "#EBF4FF",
    "info_border": "#D1E4FF",
    "info_solid": "#007AFF",
    "neutral_fg": "#6E6E73",
    "neutral_bg": "#F5F5F7",
    "neutral_border": "#E2E2E6",
    "chart_secondary": "#98989D",
}

RGB = {key: hex_to_rgb(value) for key, value in C.items()}

SP = {1: 4, 2: 8, 3: 12, 4: 16, 5: 20, 6: 24, 8: 32, 10: 40, 12: 48}
