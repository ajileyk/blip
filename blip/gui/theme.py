def hex_to_rgb(h: str) -> tuple[int, int, int]:
    """Convert a six-digit hex color to an RGB tuple."""
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


C = {
    "sidebar_bg": "#0F1B3D",
    "sidebar_hover": "#17285A",
    "sidebar_active": "#1F3373",
    "sidebar_divider": "#25356B",
    "sidebar_text": "#C9D3F0",
    "sidebar_text_dim": "#8E9BC4",
    "sidebar_accent": "#6F8BFF",
    "canvas": "#F4F6FB",
    "card": "#FFFFFF",
    "card_inset": "#F8F9FD",
    "row_alt": "#FAFBFE",
    "row_hover": "#F1F4FC",
    "row_selected": "#E8EDFF",
    "track": "#E7EBF5",
    "border": "#E3E7F1",
    "border_strong": "#CBD2E3",
    "divider": "#EDF0F7",
    "text": "#111A33",
    "text_secondary": "#4A5573",
    "text_muted": "#5F6B8A",
    "text_disabled": "#9AA3BC",
    "text_on_primary": "#FFFFFF",
    "link": "#2F4BE0",
    "primary": "#3B5BFF",
    "primary_hover": "#2F4BE0",
    "primary_pressed": "#243BB8",
    "primary_disabled": "#B8C4FA",
    "primary_soft": "#E8EDFF",
    "primary_soft_border": "#C7D2FF",
    "secondary_hover_bg": "#F4F6FB",
    "secondary_hover_border": "#B6BFD8",
    "secondary_pressed_bg": "#E8EDFF",
    "ok_fg": "#0F7A4A",
    "ok_bg": "#E3F6EC",
    "ok_border": "#BFE6D2",
    "ok_solid": "#16A36A",
    "warn_fg": "#8A5A00",
    "warn_bg": "#FFF3D6",
    "warn_border": "#F5DDA0",
    "warn_solid": "#C77700",
    "bad_fg": "#B42318",
    "bad_bg": "#FDE8E6",
    "bad_border": "#F7C1BB",
    "bad_solid": "#D92D20",
    "info_fg": "#2F4BE0",
    "info_bg": "#E8EDFF",
    "info_border": "#C7D2FF",
    "info_solid": "#3B5BFF",
    "neutral_fg": "#4A5573",
    "neutral_bg": "#EEF1F8",
    "neutral_border": "#DCE1EE",
    "chart_secondary": "#9AA6C6",
}

RGB = {key: hex_to_rgb(value) for key, value in C.items()}

SP = {1: 4, 2: 8, 3: 12, 4: 16, 5: 20, 6: 24, 8: 32, 10: 40, 12: 48}
