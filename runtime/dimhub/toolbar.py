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


def build(hub, parent=None, bar=None):
    """Fill a toolbar with the hub button and tool buttons. With bar=None a new
    QToolBar is created; otherwise the given one is emptied and refilled in place,
    so it stays exactly where it is docked. Returns the QToolBar."""
    s = hub.settings
    t = themes.get(s.get("Toolbar", "Theme"))
    size_key = s.get("Toolbar", "ButtonSize") or "medium"
    px = SIZES.get(size_key, 24)
    title_mode = s.get("Toolbar", "TitleMode")
    sub_mode = s.get("Toolbar", "SubtitleMode")

    if bar is None:
        bar = QtWidgets.QToolBar("DIM Hub", parent)
        bar.setObjectName(OBJECT_NAME)
    else:
        for action in bar.actions():
            widget = bar.widgetForAction(action)
            if widget is not None:
                widget.deleteLater()
        bar.clear()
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


def _remove_all(main, keep=None):
    """Remove every DIM Hub toolbar except `keep`, right away (deleteLater() alone
    leaves the old bar findable by name until the event loop runs)."""
    for old in main.findChildren(QtWidgets.QToolBar, OBJECT_NAME):
        if old is keep:
            continue
        main.removeToolBar(old)
        old.setObjectName("")
        old.hide()
        old.setParent(None)
        old.deleteLater()


# ---------------------------------------------------------------- position memory
# Saved in settings Toolbar.Position: the dock edge plus the toolbars around the
# DIM Hub bar, so the next 3ds Max session puts it back in the same spot.
_AREA_KEYS = {v: k for k, v in AREAS.items()}


def _neighbours(main, bar):
    area = main.toolBarArea(bar)
    horizontal = area in (Qt.TopToolBarArea, Qt.BottomToolBarArea)
    line = (lambda w: w.y()) if horizontal else (lambda w: w.x())
    pos = (lambda w: w.x()) if horizontal else (lambda w: w.y())
    others = [tb for tb in main.findChildren(QtWidgets.QToolBar)
              if tb is not bar and tb.parent() is main and tb.objectName() and tb.isVisible()
              and not tb.isFloating() and main.toolBarArea(tb) == area]
    same = [tb for tb in others if abs(line(tb) - line(bar)) < 4]
    after = sorted([tb for tb in same if pos(tb) > pos(bar)], key=pos)
    before = sorted([tb for tb in same if pos(tb) < pos(bar)], key=pos)
    later_lines = [tb for tb in others if line(tb) - line(bar) >= 4]
    next_line_first = min(later_lines, key=lambda w: (line(w), pos(w))) if later_lines else None
    return {
        "area": _AREA_KEYS.get(area, "top"),
        "next": after[0].objectName() if after else "",
        "prev": before[-1].objectName() if before else "",
        "next_line": next_line_first.objectName() if next_line_first else "",
    }


def save_position(hub):
    main = host.main_window()
    bar = _bar
    if main is None or bar is None or not bar.isVisible() or bar.isFloating():
        return
    position = _neighbours(main, bar)
    if position != hub.settings.get("Toolbar", "Position"):
        hub.settings.set("Toolbar", "Position", position)
    if hub.settings.get("Toolbar", "DockPosition") != position["area"]:
        hub.settings.set("Toolbar", "DockPosition", position["area"])
    global _applied_dock
    _applied_dock = position["area"]


def _place(main, bar, hub):
    """Dock a new bar where it was last time (or at the chosen edge)."""
    position = hub.settings.get("Toolbar", "Position") or {}
    area_key = position.get("area") or hub.settings.get("Toolbar", "DockPosition") or "top"
    area = AREAS.get(area_key, Qt.TopToolBarArea)

    def find(name):
        if not name:
            return None
        tb = main.findChild(QtWidgets.QToolBar, name)
        return tb if tb is not None and tb.parent() is main and main.toolBarArea(tb) == area else None

    nxt, prev, next_line = find(position.get("next")), find(position.get("prev")), find(position.get("next_line"))
    if nxt is not None:                   # someone to our right: go just before it
        main.insertToolBar(nxt, bar)
    elif prev is not None:                # last on its line: go before prev, then move prev back in front
        main.insertToolBar(prev, bar)
        main.insertToolBar(bar, prev)
    elif next_line is not None:           # alone on a line above next_line
        main.insertToolBar(next_line, bar)
        main.insertToolBarBreak(next_line)
    else:
        main.addToolBar(area, bar)


class _MoveWatcher(QtCore.QObject):
    """Saves the bar position (debounced) whenever the user drags it."""

    def __init__(self, hub):
        super(_MoveWatcher, self).__init__()
        self.hub = hub
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(800)
        self.timer.timeout.connect(lambda: save_position(self.hub))

    def eventFilter(self, obj, event):
        if event.type() in (QtCore.QEvent.Move, QtCore.QEvent.Show):
            self.timer.start()
        return False


_watcher = None
_applied_dock = None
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
    """Bring the docked toolbar in line with settings, without moving it.
    No-op outside Max."""
    global _bar, _watcher, _applied_dock
    main = host.main_window()
    if main is None or not isinstance(main, QtWidgets.QMainWindow):
        return
    existing = [tb for tb in main.findChildren(QtWidgets.QToolBar, OBJECT_NAME) if tb.parent() is main]
    keep = existing[0] if existing else None
    _remove_all(main, keep=keep)
    if not hub.settings.get("Toolbar", "Visible"):
        _remove_all(main)
        _bar = None
        return
    dock = hub.settings.get("Toolbar", "DockPosition") or "top"
    if keep is not None:
        _bar = build(hub, main, bar=keep)              # refill in place: position untouched
        if _applied_dock is not None and dock != _applied_dock:
            # Dock position changed in Settings: move it there and forget the old spot.
            hub.settings.set("Toolbar", "Position", {"area": dock, "next": "", "prev": "", "next_line": ""})
            main.addToolBar(AREAS.get(dock, Qt.TopToolBarArea), _bar)
    else:
        _bar = build(hub, main)
        _place(main, _bar, hub)
    _applied_dock = dock
    if _watcher is None:
        _watcher = _MoveWatcher(hub)
    _bar.removeEventFilter(_watcher)
    _bar.installEventFilter(_watcher)
    _bar.show()


def remove():
    global _bar
    main = host.main_window()
    if main is None:
        return
    _remove_all(main)
    _bar = None
