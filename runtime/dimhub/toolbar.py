"""Docked DIM Hub toolbar inside the 3ds Max main window.

First button opens the Manager; then one button per visible installed tool,
in the order chosen in the Manager / Toolbar Configurator.
"""

from . import host
from .qt import QtCore, QtGui, QtWidgets, Qt
from .ui import icons, theme as themes
from .ui.cards import tool_pixmap

OBJECT_NAME = "DIMHubToolbar"
SIZES = {"large": 32, "medium": 24, "small": 16, "icon": 24}
AREAS = {"top": Qt.TopToolBarArea, "bottom": Qt.BottomToolBarArea, "left": Qt.LeftToolBarArea, "right": Qt.RightToolBarArea}

_bar = None


def _qss(t):
    return """
QToolBar#{name} {{ background: {bg}; border: none; spacing: 4px; padding: 2px; }}
QToolBar#{name} QToolButton {{
    background: transparent; color: {text}; border: 1px solid transparent; border-radius: 6px;
    padding: 3px 6px; font-family: "Segoe UI"; font-size: 11px;
}}
QToolBar#{name} QToolButton:hover {{ background: {accent_fill}; border-color: {accent}; color: {accent_light}; }}
QToolBar#{name} QToolButton#hubButton {{ border-color: {border_strong}; }}
QToolBar#{name} QToolButton#hubButtonAlert {{ border-color: {accent}; background: {accent_fill}; color: {accent_light}; font-weight: 600; }}
""".format(name=OBJECT_NAME, **t)


def build(hub, parent=None):
    """Create (or rebuild) the toolbar widget. Returns the QToolBar."""
    s = hub.settings
    t = themes.get(s.get("Toolbar", "Theme"))
    size_key = s.get("Toolbar", "ButtonSize") or "medium"
    px = SIZES.get(size_key, 24)
    title_mode = s.get("Toolbar", "TitleMode")
    sub_mode = s.get("Toolbar", "SubtitleMode")

    bar = QtWidgets.QToolBar("DIM Hub", parent)
    bar.setObjectName(OBJECT_NAME)
    bar.setIconSize(QtCore.QSize(px, px))
    bar.setStyleSheet(_qss(t))
    if size_key == "icon" or title_mode == "none":
        style = Qt.ToolButtonIconOnly
    elif size_key == "large":
        style = Qt.ToolButtonTextUnderIcon
    else:
        style = Qt.ToolButtonTextBesideIcon
    bar.setToolButtonStyle(style)

    hub_btn = QtWidgets.QToolButton()
    hub_btn.setObjectName("hubButton")
    hub_btn.setIcon(QtGui.QIcon(icons.logo_pixmap(t, px)))
    hub_btn.setIconSize(QtCore.QSize(px, px))
    pending = len(hub.updates()) + len(hub.new_tools()) + (1 if hub.runtime_update() and not hub.runtime_staged else 0)
    hub_btn.setToolTip("DIM Hub Manager" + ("  -  {} update(s) / new tool(s) waiting".format(pending) if pending else ""))
    hub_btn.setText("DIM Hub ({})".format(pending) if pending else "DIM Hub")
    if pending:
        hub_btn.setObjectName("hubButtonAlert")
    # The hub button always shows its name (and update count), whatever the tool buttons use.
    hub_btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon if size_key == "large" else Qt.ToolButtonTextBesideIcon)
    from . import open_manager
    hub_btn.clicked.connect(lambda: open_manager())
    bar.addWidget(hub_btn)
    bar.addSeparator()

    hidden = set(s.get("Toolbar", "Hidden") or [])
    for view in hub.installed():
        if view["id"] in hidden:
            continue
        sub = {"version": "v" + view["version"], "author": view["author"]}.get(sub_mode, "")
        label = view["name"] if not sub or style != Qt.ToolButtonTextBesideIcon else "{}\n{}".format(view["name"], sub)
        btn = QtWidgets.QToolButton()
        btn.setIcon(QtGui.QIcon(tool_pixmap(view, t, px)))
        btn.setIconSize(QtCore.QSize(px, px))
        btn.setText(label)
        btn.setToolTip("{} v{}".format(view["name"], view["version"]))
        btn.setToolButtonStyle(style)
        btn.clicked.connect(lambda _=False, pid=view["id"]: hub.run(pid))
        bar.addWidget(btn)
    return bar


def _remove_all(main):
    """Remove every DIM Hub toolbar now. deleteLater() alone leaves the old bar
    findable by name until the event loop runs, so a quick second rebuild would
    remove that one again and leave the newer bar behind as a duplicate."""
    for old in main.findChildren(QtWidgets.QToolBar, OBJECT_NAME):
        main.removeToolBar(old)
        old.setObjectName("")
        old.hide()
        old.setParent(None)
        old.deleteLater()


_pending_hub = None


def schedule_refresh(hub):
    """Coalesce bursts of changes (catalog check, settings saves) into one rebuild."""
    global _pending_hub
    if _pending_hub is None:
        QtCore.QTimer.singleShot(150, _flush)
    _pending_hub = hub


def _flush():
    global _pending_hub
    hub, _pending_hub = _pending_hub, None
    if hub is not None:
        refresh(hub)


def refresh(hub):
    """Rebuild the docked toolbar in Max to match settings. No-op outside Max."""
    global _bar
    main = host.main_window()
    if main is None or not isinstance(main, QtWidgets.QMainWindow):
        return
    _remove_all(main)
    _bar = None
    if not hub.settings.get("Toolbar", "Visible"):
        return
    _bar = build(hub, main)
    main.addToolBar(AREAS.get(hub.settings.get("Toolbar", "DockPosition"), Qt.TopToolBarArea), _bar)
    _bar.show()


def remove():
    main = host.main_window()
    if main is None:
        return
    _remove_all(main)
