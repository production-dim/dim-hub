"""Docked DIM Hub toolbar inside the 3ds Max main window.

It holds the DIM Hub button only (opens the Manager, turns orange with the number
of pending updates). Tool buttons live on the shared DIM Tools toolbars, one per
category, in NN order, so a button never shows twice: see suitebar.py. DIM Hub docks
those toolbars right after its own, in the same style, each in its category's color.
"""

from . import categories, host
from .qt import QtCore, QtGui, QtWidgets, Qt
from .ui import icons, theme as themes

OBJECT_NAME = "DIMHubToolbar"
SIZES = {"large": 32, "medium": 24, "small": 16, "icon": 24}
AREAS = {"top": Qt.TopToolBarArea, "bottom": Qt.BottomToolBarArea, "left": Qt.LeftToolBarArea, "right": Qt.RightToolBarArea}

_bar = None


def _qss(t, name=OBJECT_NAME):
    return """
QToolBar#{name} {{ background: {bg}; border: none; spacing: 4px; padding: 2px; }}
QToolBar#{name} QToolButton {{
    background: transparent; color: {text}; border: 1px solid transparent; border-radius: 6px;
    padding: 3px 6px; font-family: "Segoe UI"; font-size: 11px;
}}
QToolBar#{name} QToolButton#hubButton {{ border-color: {border_strong}; }}
QToolBar#{name} QToolButton#hubButtonAlert {{ border-color: {accent}; background: {accent_fill}; color: {accent_light}; font-weight: 600; }}
QToolBar#{name} QToolButton:checked {{ border-color: {accent}; background: {accent_fill}; color: {accent_light}; }}
QToolBar#{name} QToolButton:hover, QToolBar#{name} QToolButton#hubButton:hover,
QToolBar#{name} QToolButton:pressed, QToolBar#{name} QToolButton#hubButton:pressed {{
    background: {accent_fill}; border-color: {accent}; color: {accent_light};
}}
""".format(name=name, **t)


def build(hub, parent=None, bar=None):
    """Fill a toolbar with the DIM Hub button. With bar=None a new
    QToolBar is created; otherwise the given one is emptied and refilled in place,
    so it stays exactly where it is docked. Returns the QToolBar."""
    s = hub.settings
    t = themes.get(s.get("Toolbar", "Theme"))
    size_key = s.get("Toolbar", "ButtonSize") or "medium"
    px = SIZES.get(size_key, 24)
    title_mode = s.get("Toolbar", "TitleMode")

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
    bar.setToolButtonStyle(tool_button_style(s))

    hub_btn = QtWidgets.QToolButton()
    hub_btn.setObjectName("hubButton")
    # Bare hub glyph (no tile) so it fills the same space as the tool icons beside it.
    hub_btn.setIcon(QtGui.QIcon(icons.pixmap("hub", t["accent"], px)))
    hub_btn.setIconSize(QtCore.QSize(px, px))
    pending = len(hub.updates()) + len(hub.new_tools()) + (1 if hub.runtime_update() and not hub.runtime_staged else 0)
    hub_btn.setToolTip("DIM Hub Manager" + ("  -  {} update(s) / new tool(s) waiting".format(pending) if pending else ""))
    hub_btn.setText("DIM Hub ({})".format(pending) if pending else "DIM Hub")
    if pending:
        hub_btn.setObjectName("hubButtonAlert")
    # The hub button always shows its name (and update count) to the right of its icon,
    # at the same icon size as the tool buttons, whatever style the tool buttons use.
    hub_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    from . import open_manager
    hub_btn.clicked.connect(lambda: open_manager())
    bar.addWidget(hub_btn)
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
              if tb is not bar and tb.objectName() not in categories.BAR_NAMES.values()   # they follow this bar
              and tb.parent() is main and tb.objectName() and tb.isVisible()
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
    try:
        attach_suite_bars(hub, _bar)
    except Exception:  # noqa: BLE001
        from . import log
        log.error("Could not dock the DIM Tools toolbars")


_suite_docked = {}   # category: the QToolBar already docked in this session


def tool_button_style(settings):
    """Button style of the tool buttons, from Toolbar > Button size / Title."""
    size_key = settings.get("Toolbar", "ButtonSize") or "medium"
    if size_key == "icon" or settings.get("Toolbar", "TitleMode") == "none":
        return Qt.ToolButtonIconOnly
    if size_key == "large":
        return Qt.ToolButtonTextUnderIcon
    return Qt.ToolButtonTextBesideIcon


def suite_bars(main):
    """[(category, QToolBar)] of the shared toolbars that exist, in category order."""
    found = []
    for category in categories.CATEGORIES:
        for tb in main.findChildren(QtWidgets.QToolBar, categories.BAR_NAMES[category]):
            if tb.parent() is main:
                found.append((category, tb))
                break
    return found


def attach_suite_bars(hub, hub_bar=None):
    """Style the shared toolbars like the DIM Hub bar (Toolbar > Button size: icon only, or
    icon + name), each in its category's color, and dock them after the DIM Hub button in
    category order. Each one is docked once per session, and again if it is recreated, so a
    bar the user drags stays where it was left. Returns True if any bar was found."""
    main = host.main_window()
    hub_bar = hub_bar or _bar
    if main is None or not isinstance(main, QtWidgets.QMainWindow):
        return False
    bars = suite_bars(main)
    t = themes.get(hub.settings.get("Toolbar", "Theme"))
    px = SIZES.get(hub.settings.get("Toolbar", "ButtonSize") or "medium", 24)
    after = hub_bar if hub_bar is not None and hub_bar.isVisible() and not hub_bar.isFloating() else None
    for category, bar in bars:
        name = bar.objectName()
        bar.setIconSize(QtCore.QSize(px, px))
        bar.setToolButtonStyle(tool_button_style(hub.settings))
        # A strip in the category's color marks where each toolbar starts.
        bar.setStyleSheet(_qss(themes.for_category(t, category), name)
                          + "QToolBar#%s { border-left: 3px solid %s; }" % (name, categories.COLORS[category]))
        if after is None or not bar.isVisible():   # hidden: no tool of this category installed
            continue
        if _suite_docked.get(category) is not bar:
            main.insertToolBar(after, bar)   # bar before the previous one ...
            main.insertToolBar(bar, after)   # ... then that one back in front
            bar.show()
            _suite_docked[category] = bar
        if not bar.isFloating() and main.toolBarArea(bar) == main.toolBarArea(after):
            after = bar
    return bool(bars)


def attach_suite_bars_soon(hub):
    """At start-up the suite toolbars may be built a few seconds after DIM Hub's."""
    for ms in (300, 2000, 6000, 12000):
        QtCore.QTimer.singleShot(ms, lambda: attach_suite_bars(hub))


def remove():
    global _bar
    main = host.main_window()
    if main is None:
        return
    _remove_all(main)
    _bar = None
