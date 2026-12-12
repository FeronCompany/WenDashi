"""统一视觉主题：支持深色 / 浅色两套配色，可在运行时切换。"""

FONT_CN = "Microsoft YaHei UI"
FONT_NUM = "Consolas"

DARK = {
    "BG": "#0E1117",
    "SIDEBAR": "#12161F",
    "PANEL": "#171C26",
    "PANEL_ALT": "#1C2230",
    "PANEL_HOVER": "#202838",
    "BORDER": "#252C3B",
    "BORDER_SOFT": "#1E2532",
    "TEXT": "#E8ECF4",
    "TEXT_SUB": "#9AA4B6",
    "TEXT_DIM": "#6B7587",
    "ACCENT": "#4C8DFF",
    "ACCENT_DARK": "#2E6BD8",
    "GREEN": "#3DD68C",
    "AMBER": "#F5B942",
    "RED": "#FF5F6D",
    "PURPLE": "#A78BFA",
    "CYAN": "#3ECFDC",
    "TINT_ACCENT": "#152033",
    "TINT_CYAN": "#12252A",
    "TINT_PURPLE": "#1E1A2E",
    "TINT_GREEN": "#12251C",
    "TINT_AMBER": "#2A2113",
    "TINT_RED": "#2A1519",
}

LIGHT = {
    "BG": "#F3F5FA",
    "SIDEBAR": "#FFFFFF",
    "PANEL": "#FFFFFF",
    "PANEL_ALT": "#F6F8FC",
    "PANEL_HOVER": "#EDF1F8",
    "BORDER": "#E1E7F0",
    "BORDER_SOFT": "#ECF0F7",
    "TEXT": "#101828",
    "TEXT_SUB": "#475467",
    "TEXT_DIM": "#98A2B3",
    "ACCENT": "#2F7DF6",
    "ACCENT_DARK": "#1F65D6",
    "GREEN": "#12A150",
    "AMBER": "#C9790A",
    "RED": "#E5484D",
    "PURPLE": "#7553E8",
    "CYAN": "#0E93A8",
    "TINT_ACCENT": "#E8F0FE",
    "TINT_CYAN": "#E4F6F8",
    "TINT_PURPLE": "#EFEAFD",
    "TINT_GREEN": "#E6F7EE",
    "TINT_AMBER": "#FCF1DF",
    "TINT_RED": "#FDEAEB",
}

THEMES = {"dark": DARK, "light": LIGHT}
LABELS = {"dark": "深色（默认）", "light": "浅色"}

CURRENT = "dark"

# 与配色同名的模块级变量，供各处直接引用（切换主题时原地更新）
BG = DARK["BG"]
SIDEBAR = DARK["SIDEBAR"]
PANEL = DARK["PANEL"]
PANEL_ALT = DARK["PANEL_ALT"]
PANEL_HOVER = DARK["PANEL_HOVER"]
BORDER = DARK["BORDER"]
BORDER_SOFT = DARK["BORDER_SOFT"]

TEXT = DARK["TEXT"]
TEXT_SUB = DARK["TEXT_SUB"]
TEXT_DIM = DARK["TEXT_DIM"]

ACCENT = DARK["ACCENT"]
ACCENT_DARK = DARK["ACCENT_DARK"]
GREEN = DARK["GREEN"]
AMBER = DARK["AMBER"]
RED = DARK["RED"]
PURPLE = DARK["PURPLE"]
CYAN = DARK["CYAN"]

TINT_ACCENT = DARK["TINT_ACCENT"]
TINT_CYAN = DARK["TINT_CYAN"]
TINT_PURPLE = DARK["TINT_PURPLE"]
TINT_GREEN = DARK["TINT_GREEN"]
TINT_AMBER = DARK["TINT_AMBER"]
TINT_RED = DARK["TINT_RED"]

SEVERITY = {
    "high": (RED, TINT_RED),
    "medium": (AMBER, TINT_AMBER),
    "low": (ACCENT, TINT_ACCENT),
    "safe": (GREEN, TINT_GREEN),
}


def apply(name):
    """切换主题：把配色写回模块级变量（需随后重建界面）。"""
    global CURRENT
    palette = THEMES.get(name) or DARK
    CURRENT = name if name in THEMES else "dark"
    g = globals()
    for key, value in palette.items():
        g[key] = value
    SEVERITY.update({
        "high": (RED, TINT_RED),
        "medium": (AMBER, TINT_AMBER),
        "low": (ACCENT, TINT_ACCENT),
        "safe": (GREEN, TINT_GREEN),
    })
    return CURRENT


def is_dark():
    return CURRENT == "dark"


def font(size=10, weight="normal", family=FONT_CN):
    return (family, size, weight)


def num_font(size=10, weight="bold"):
    return (FONT_NUM, size, weight)
