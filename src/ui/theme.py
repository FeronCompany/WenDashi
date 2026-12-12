"""统一视觉主题：深色、克制、强调色分层。"""

FONT_CN = "Microsoft YaHei UI"
FONT_NUM = "Consolas"

BG = "#0E1117"
SIDEBAR = "#12161F"
PANEL = "#171C26"
PANEL_ALT = "#1C2230"
PANEL_HOVER = "#202838"
BORDER = "#252C3B"
BORDER_SOFT = "#1E2532"

TEXT = "#E8ECF4"
TEXT_SUB = "#9AA4B6"
TEXT_DIM = "#6B7587"

ACCENT = "#4C8DFF"
ACCENT_DARK = "#2E6BD8"
GREEN = "#3DD68C"
AMBER = "#F5B942"
RED = "#FF5F6D"
PURPLE = "#A78BFA"
CYAN = "#3ECFDC"

SEVERITY = {
    "high": (RED, "#2A1519"),
    "medium": (AMBER, "#2A2113"),
    "low": (ACCENT, "#141E2E"),
    "safe": (GREEN, "#12251C"),
}


def font(size=10, weight="normal", family=FONT_CN):
    return (family, size, weight)


def num_font(size=10, weight="bold"):
    return (FONT_NUM, size, weight)
