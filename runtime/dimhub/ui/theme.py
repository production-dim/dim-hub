"""Themes and the Manager/Settings stylesheet. DIM orange is the default."""

from .. import categories
from . import icons

THEMES = {
    "dim-orange": {
        "label": "DIM Orange (default)",
        "bg": "#121212", "bg2": "#18130c",
        "panel": "#1a1a1a", "panel_hover": "#202020", "field": "#161616",
        "border": "#2c2c2c", "border_strong": "#3a3a3a",
        "text": "#ececec", "text_dim": "#a9a9a9", "text_muted": "#6f6f6f",
        "accent": "#f2a93c", "accent_light": "#ffbe55", "accent_fill": "#241b0d", "accent_pressed": "#d69126",
        "danger": "#ef6a5f", "danger_fill": "#2a1513", "badge": "#2a2a2a",
        "online": "#f2a93c",
    },
    "graphite": {
        "label": "Graphite",
        "bg": "#1d1d1d", "bg2": "#232323",
        "panel": "#262626", "panel_hover": "#2c2c2c", "field": "#202020",
        "border": "#363636", "border_strong": "#444444",
        "text": "#e6e6e6", "text_dim": "#a3a3a3", "text_muted": "#727272",
        "accent": "#f2a93c", "accent_light": "#ffbe55", "accent_fill": "#2d2213", "accent_pressed": "#d69126",
        "danger": "#ef6a5f", "danger_fill": "#2e1917", "badge": "#333333",
        "online": "#f2a93c",
    },
    "3dsmax-dark": {
        "label": "3ds Max Dark",
        "bg": "#444444", "bg2": "#3d3d3d",
        "panel": "#4d4d4d", "panel_hover": "#545454", "field": "#3a3a3a",
        "border": "#5a5a5a", "border_strong": "#666666",
        "text": "#f0f0f0", "text_dim": "#c4c4c4", "text_muted": "#9a9a9a",
        "accent": "#f2a93c", "accent_light": "#ffc469", "accent_fill": "#53432b", "accent_pressed": "#d69126",
        "danger": "#ff8a80", "danger_fill": "#553a38", "badge": "#5c5c5c",
        "online": "#ffbe55",
    },
    "light-studio": {
        "label": "Light Studio",
        "bg": "#f4f2ee", "bg2": "#ece7df",
        "panel": "#ffffff", "panel_hover": "#faf7f2", "field": "#ffffff",
        "border": "#ddd6cb", "border_strong": "#cbc2b4",
        "text": "#1e1e1e", "text_dim": "#555555", "text_muted": "#8a8a8a",
        "accent": "#d68a12", "accent_light": "#b8740a", "accent_fill": "#fdf0da", "accent_pressed": "#b8740a",
        "danger": "#c9372c", "danger_fill": "#fbe5e3", "badge": "#ebe5db",
        "online": "#b8740a",
    },
}

DEFAULT = "dim-orange"


def get(name):
    return THEMES.get(name) or THEMES[DEFAULT]


def _mix(a, b, amount):
    """`amount` of color a over color b, both "#rrggbb"."""
    pair = zip((int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5)))
    return "#" + "".join("{:02x}".format(int(round(x * amount + y * (1 - amount)))) for x, y in pair)


def for_category(t, category):
    """The theme with the category's color as its accent (its 3ds Max toolbar)."""
    color = categories.COLORS[category]
    if color == THEMES[DEFAULT]["accent"]:
        return t
    return dict(t, accent=color, accent_light=_mix(color, t["text"], 0.7), accent_fill=_mix(color, t["bg"], 0.16))


def qss(t):
    chevron = icons.icon_file("chevron-down", t["text_dim"], 14)
    check = icons.icon_file("check", t["accent_light"], 14)
    return """
* {{ font-family: "Segoe UI"; font-size: 13px; color: {text}; }}
QDialog#managerWindow, QWidget#managerRoot {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {bg}, stop:1 {bg2});
}}
QWidget#header, QWidget#tabBar, QWidget#categoryBar {{ background: transparent; border-bottom: 1px solid {border}; }}
QWidget#filterBar {{ background: transparent; }}
QWidget#footer {{ background: transparent; border-top: 1px solid {border}; }}
QAbstractButton#tab {{ font-size: 15px; }}
QLabel#appTitle {{ font-size: 19px; font-weight: 700; color: {text}; }}
QLabel#appSubtitle, QLabel#muted {{ color: {text_dim}; font-size: 12px; }}
QLabel#footerText {{ color: {text_dim}; font-size: 12px; }}
QLabel#footerLink {{ color: {accent}; font-size: 12px; }}
QLabel#online {{ color: {online}; font-size: 12px; }}
QLabel#offline {{ color: {text_muted}; font-size: 12px; }}

QPushButton#ghostButton, QToolButton#ghostButton {{
    background: {panel}; border: 1px solid {border_strong}; border-radius: 17px;
    padding: 7px 16px; color: {text}; font-size: 14px;
}}
QPushButton#ghostButton:hover, QToolButton#ghostButton:hover {{ border-color: {accent}; }}
QPushButton#ghostButton:disabled {{ color: {text_muted}; border-color: {border}; }}
QPushButton#iconButton {{
    background: {panel}; border: 1px solid {border_strong}; border-radius: 17px; padding: 0px;
}}
QPushButton#iconButton:hover {{ border-color: {accent}; }}

QPushButton#primaryButton {{
    background: {accent_fill}; border: 1px solid {accent}; border-radius: 15px;
    padding: 6px 16px; color: {accent_light}; font-size: 14px; font-weight: 600;
}}
QPushButton#primaryButton:hover {{ border-color: {accent_light}; }}
QPushButton#primaryButton:disabled {{ color: {text_muted}; border-color: {border_strong}; background: {panel}; }}
QPushButton#dangerButton {{
    background: {danger_fill}; border: 1px solid {danger}; border-radius: 15px;
    padding: 6px 16px; color: {danger}; font-size: 13px;
}}
QToolButton#moreButton {{
    background: {panel_hover}; border: 1px solid {border_strong}; border-radius: 10px;
}}
QToolButton#moreButton:hover {{ border-color: {accent}; }}
QToolButton#moreButton::menu-indicator {{ image: none; width: 0px; }}

QLineEdit, QComboBox {{
    background: {field}; border: 1px solid {border_strong}; border-radius: 10px;
    padding: 7px 10px; min-height: 22px; selection-background-color: {accent_pressed};
}}
QLineEdit:focus, QComboBox:focus, QComboBox:on {{ border-color: {accent}; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{ image: url({chevron}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
    background: {panel}; border: 1px solid {border_strong}; outline: 0; padding: 4px;
    selection-background-color: {accent_fill}; selection-color: {accent_light};
}}

QScrollArea, QScrollArea > QWidget, QWidget#cardHost {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px 4px 0px; }}
QScrollBar::handle:vertical {{ background: {border_strong}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {accent_pressed}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0px; }}

QFrame#card {{ background: {panel}; border: 1px solid {border}; border-radius: 14px; }}
QFrame#card:hover {{ border-color: {border_strong}; }}
QFrame#card[dropTarget="true"] {{ border-color: {accent}; }}
QLabel#cardTitle {{ font-size: 16px; font-weight: 700; color: {text}; background: transparent; }}
QLabel#cardMeta {{ font-size: 12px; color: {text_dim}; background: transparent; }}
QLabel#cardDesc {{ font-size: 12px; color: {text_dim}; background: transparent; }}
QLabel#iconTile {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}
QPushButton#filterChip {{
    background: transparent; color: {text_dim}; border: 1px solid {border}; border-radius: 15px;
    padding: 5px 14px; font-size: 13px; min-height: 18px;
}}
QPushButton#filterChip:hover {{ border-color: {accent}; color: {text}; }}
QPushButton#filterChip:checked {{ background: {accent_fill}; border-color: {accent}; color: {accent_light}; font-weight: 600; }}
QPushButton#filterChip:disabled {{ color: {text_muted}; border-color: {border}; }}
QLabel#chip {{
    background: {badge}; color: {text_dim}; border-radius: 8px; padding: 2px 8px; font-size: 11px;
}}
QLabel#chipAccent {{
    background: {accent_fill}; color: {accent_light}; border-radius: 8px; padding: 2px 8px; font-size: 11px; font-weight: 600;
}}
QLabel#statusOk {{ color: {accent_light}; font-size: 12px; background: transparent; }}

QFrame#emptyState {{ background: {panel}; border: 1px solid {border}; border-radius: 12px; }}
QLabel#emptyTitle {{ font-size: 20px; font-weight: 700; color: {text}; }}
QLabel#emptyText {{ color: {text_dim}; font-size: 13px; }}

QFrame#banner {{ background: {accent_fill}; border: 1px solid {accent}; border-radius: 10px; }}
QLabel#bannerText {{ color: {accent_light}; background: transparent; }}

QMenu {{ background: {panel}; border: 1px solid {border_strong}; padding: 6px; border-radius: 8px; }}
QMenu::item {{ padding: 7px 26px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {accent_fill}; color: {accent_light}; }}
QMenu::item:disabled {{ color: {text_muted}; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 5px 6px; }}
QMenu::icon {{ padding-left: 8px; }}

/* ---------- settings / dialogs ---------- */
QDialog#settingsDialog, QDialog#detailsDialog, QDialog#toolbarDialog {{ background: {bg}; }}
QFrame#dialogFrame {{ background: {bg}; border: 1px solid {border_strong}; border-radius: 6px; }}
QWidget#dialogHeader {{ border-bottom: 1px solid {border}; background: transparent; }}
QLabel#dialogTitle {{ font-size: 19px; font-weight: 700; }}
QPushButton#closeButton {{ background: transparent; border: none; border-radius: 6px; }}
QPushButton#closeButton:hover {{ background: {panel_hover}; }}
QWidget#settingsNavHost {{ background: {field}; border-right: 1px solid {border}; }}
QListWidget#settingsNav {{ background: transparent; border: none; outline: 0; padding: 12px 10px; }}
QListWidget#settingsNav::item {{ padding: 9px 12px; border-radius: 6px; margin-bottom: 4px; color: {text}; }}
QListWidget#settingsNav::item:hover {{ background: {panel_hover}; }}
QListWidget#settingsNav::item:selected {{ background: {accent_fill}; color: {accent_light}; }}
QLabel#pageTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#pageText {{ color: {text_dim}; }}
QLabel#fieldLabel {{ color: {text}; }}
QLabel#dangerTitle {{ font-size: 14px; font-weight: 700; color: {text}; }}
QFrame#infoBox {{ background: {field}; border: 1px solid {border}; border-radius: 8px; }}
QLabel#infoTitle {{ font-weight: 700; background: transparent; }}
QLabel#infoText {{ color: {text_dim}; background: transparent; }}
QListWidget#toolbarList {{ background: {field}; border: 1px solid {border}; border-radius: 10px; padding: 6px; outline: 0; }}
QListWidget#toolbarList::item {{ padding: 8px; border-radius: 6px; }}
QListWidget#toolbarList::item:selected {{ background: {accent_fill}; color: {accent_light}; }}
QListWidget#toolbarList::indicator {{ width: 16px; height: 16px; border: 1px solid {border_strong}; border-radius: 4px; background: {bg}; }}
QListWidget#toolbarList::indicator:checked {{ border-color: {accent}; background: {accent_fill}; image: url({check}); }}
QTextBrowser {{ background: {field}; border: 1px solid {border}; border-radius: 10px; padding: 8px; color: {text_dim}; }}
QToolTip {{ background: {panel}; color: {text}; border: 1px solid {border_strong}; padding: 4px 6px; }}
""".format(chevron=chevron, check=check, **t)
