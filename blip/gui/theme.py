def hex_to_rgb(h: str) -> tuple[int, int, int]:
    """Convert a six-digit hex color to an RGB tuple."""
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


C = {
    "sidebar_bg": "#ECECF1",
    "sidebar_hover": "#E5E5EA",
    "sidebar_active": "#007AFF",
    "sidebar_divider": "#E5E5EA",
    "sidebar_text": "#1C1C1E",
    "sidebar_text_dim": "#636366",
    "sidebar_accent": "#007AFF",
    "canvas": "#F2F2F7",
    "card": "#FFFFFF",
    "card_inset": "#F9F9FB",
    "row_alt": "#F9F9FB",
    "row_hover": "#F5F5FA",
    "row_selected": "#EBF4FF",
    "track": "#E5E5EA",
    "border": "#E5E5EA",
    "border_strong": "#D1D1D6",
    "divider": "#E5E5EA",
    "text": "#1C1C1E",
    "text_secondary": "#636366",
    "text_muted": "#8E8E93",
    "text_disabled": "#AEAEB2",
    "text_on_primary": "#FFFFFF",
    "link": "#007AFF",
    "primary": "#007AFF",
    "primary_hover": "#0066D6",
    "primary_pressed": "#005BB5",
    "primary_disabled": "#B8D7FF",
    "primary_soft": "#EBF4FF",
    "primary_soft_border": "#D1E4FF",
    "secondary_hover_bg": "#F5F5FA",
    "secondary_hover_border": "#D1D1D6",
    "secondary_pressed_bg": "#EBF4FF",
    "ok_fg": "#1E7E34",
    "ok_bg": "#EAF9EE",
    "ok_border": "#C6EBD0",
    "ok_solid": "#34C759",
    "warn_fg": "#A35700",
    "warn_bg": "#FFF4E5",
    "warn_border": "#F5DDBD",
    "warn_solid": "#FF9500",
    "bad_fg": "#C81E1E",
    "bad_bg": "#FFECEB",
    "bad_border": "#F4C8C5",
    "bad_solid": "#FF3B30",
    "info_fg": "#0062CC",
    "info_bg": "#EBF4FF",
    "info_border": "#D1E4FF",
    "info_solid": "#007AFF",
    "neutral_fg": "#636366",
    "neutral_bg": "#F2F2F7",
    "neutral_border": "#E5E5EA",
    "chart_secondary": "#AEAEB2",
}

RGB = {key: hex_to_rgb(value) for key, value in C.items()}

SP = {1: 4, 2: 8, 3: 12, 4: 16, 5: 20, 6: 24, 8: 32, 10: 40, 12: 48}
