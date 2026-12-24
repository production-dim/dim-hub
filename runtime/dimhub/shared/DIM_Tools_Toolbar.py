# DIM_Tools_Toolbar.py
# DIM Studio - DIM Tools suite - shared DIM Tools toolbars
# Version 2.0.1 (2026-12-24): bar order Utilities, Modeling, Materials, Camera; a new bar goes to
#   its place between the others
# Version 2.0.0 (2026-12-24): one toolbar per category (Utilities, Modeling, Camera, Materials)
# Version 1.3.1 (2026-12-18): the icon of an on/off button changes right after a click
# Version 1.3.0 (2026-12-18): right click ("right_click" in toolbar_entry.json)
# Version 1.2.0 (2026-12-17): on/off buttons ("toggle" in toolbar_entry.json)
# Version 1.1.0 (2026-12-17): buttons always show icon and name
#
# One toolbar per category for the whole suite. Every installed tool leaves a
# toolbar_entry.json in (getDir #userScripts)\DIM_Tools\<Tool>\ and this module builds the
# bars from those files, each sorted by "order" (the NN number of the tool). Uninstalling a
# tool removes its folder, so its button disappears on the next refresh; a bar without
# buttons is hidden.
# Shipped inside every tool package; the installer keeps the newest copy.
#
# toolbar_entry.json: order, macro, category, label, tooltip, icon, version, and optional
#   bar        category of the tool: Utilities, Modeling, Camera or Materials. ("category" is
#              the macroScript category, always "DIM Tools".) Packages older than 2.0.0 do not
#              have it: DEFAULT_BARS places them
#   always_on  true: the button always looks pressed (tool cannot be switched off)
#   toggle     MAXScript expression that returns true while the tool is ON; the button
#              shows that state (pressed = ON) and follows it when changed elsewhere
#   icon_on / icon_off   icons for the two states of a toggle button
#   right_click    MAXScript expression run on right click (for example, open the settings).
#              The 3ds Max toolbar menu is not shown on that button. Without this key the
#              button keeps the normal right click
#   widget_module  sys.modules name of a tool that owns a widget for the bar (for example a
#              list + button): its .manager.action (a QWidgetAction) is placed at the
#              tool's NN position instead of a plain button
# ASCII only.

import json
import os
import sys
import types

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    QAction = QtGui.QAction
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    QAction = QtWidgets.QAction

import qtmax
from pymxs import runtime as rt

TOOLBAR_VERSION = "2.0.1"
# (category, objectName), in the order the bars are placed. Materials keeps the objectName of
# the single toolbar of 1.x: that bar is reused, and DIM Multi Assign 2.0.1 looks for its
# list and button there.
BARS = (
    ("Utilities", "DIMToolsToolbar_Utilities"),
    ("Modeling", "DIMToolsToolbar_Modeling"),
    ("Materials", "DIMToolsToolbar"),
    ("Camera", "DIMToolsToolbar_Camera"),
)
# Tools whose toolbar_entry.json has no "bar", by macro. Anything else goes to Utilities.
DEFAULT_BARS = {
    "RC_PendienteEntrePuntos": "Modeling", "AXEL_ConnectMulti": "Modeling",
    "AXEL_DropToSurface": "Modeling", "AXEL_ConnectLado": "Modeling", "RotateRefZ": "Modeling",
    "AXEL_AlinearPuntos": "Modeling", "DIM_Floor_Tools": "Modeling",
    "DIM_Populate_Terrain": "Modeling", "DIMHub_vt_dim_exporter": "Modeling",
    "DIMHub_dim_planter_builder": "Modeling", "DIMHub_mapping_tool": "Modeling",
    "DIMHub_dim_geo_optimizer": "Modeling",
    "DIM_Cam_Explorer": "Camera", "DIM_Composition_Guides": "Camera",
    "DIMHub_viewport_capture": "Camera", "DIMHub_viewport_recorder": "Camera",
    "AXEL_CoronaDrop": "Materials", "DIM_Foliage_Tint": "Materials",
    "AXEL_MultiAssign": "Materials", "DIM_Remove_Material": "Materials",
    "DIM_Show_Textures": "Materials", "AXEL_SlateCopyPaste": "Materials",
}
STATE_KEY = "dim_tools_toolbar_state"

_state = sys.modules.get(STATE_KEY)
if _state is None:
    _state = types.ModuleType(STATE_KEY)
    _state.actions = {}
    sys.modules[STATE_KEY] = _state


def suite_root():
    return os.path.join(str(rt.getDir(rt.Name("userScripts"))), "DIM_Tools")


def read_entries():
    entries = []
    root = suite_root()
    if not os.path.isdir(root):
        return entries
    for name in os.listdir(root):
        path = os.path.join(root, name, "toolbar_entry.json")
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["_folder"] = os.path.dirname(path)
            entries.append(data)
        except Exception as exc:
            print("[DIM Tools toolbar] skipped %s: %s" % (path, exc))
    entries.sort(key=lambda e: (int(e.get("order", 99)), e.get("label", "")))
    return entries


def bar_of(entry):
    """Category (toolbar) of a toolbar_entry.json."""
    name = entry.get("bar")
    if name not in dict(BARS):
        name = DEFAULT_BARS.get(entry.get("macro"), "Utilities")
    return name


def _dock(main, bar, category, bars):
    """Dock a new bar in its place: before the next category's bar, or after the previous one."""
    order = [c for c, _name in BARS]
    docked = [c for c in order if c in bars and not bars[c].isFloating()
              and main.toolBarArea(bars[c]) != QtCore.Qt.NoToolBarArea]
    later = [c for c in docked if order.index(c) > order.index(category)]
    earlier = [c for c in docked if order.index(c) < order.index(category)]
    if later:
        main.insertToolBar(bars[later[0]], bar)
    elif earlier:  # Qt only inserts before: go before the previous bar, then put it back in front
        previous = bars[earlier[-1]]
        shown = previous.isVisible()
        main.insertToolBar(previous, bar)
        main.insertToolBar(bar, previous)
        previous.setVisible(shown)
    else:
        main.addToolBar(QtCore.Qt.TopToolBarArea, bar)


def _toolbars(wanted):
    """{category: QToolBar} of the bars that exist, creating the missing ones in `wanted`."""
    main = qtmax.GetQMaxMainWindow()
    bars = {}
    for category, name in BARS:
        bar = main.findChild(QtWidgets.QToolBar, name)
        if bar is not None:
            bar.setWindowTitle("DIM " + category)  # the 1.x bar was "DIM Tools"
            bars[category] = bar
    # A new bar looks like the ones already there (DIM Hub may have restyled them).
    model = next(iter(bars.values()), None)
    for category, name in BARS:
        if category in bars or category not in wanted:
            continue
        bar = QtWidgets.QToolBar("DIM " + category, main)
        bar.setObjectName(name)
        bar.setIconSize(model.iconSize() if model else QtCore.QSize(24, 24))
        bar.setToolButtonStyle(model.toolButtonStyle() if model else QtCore.Qt.ToolButtonTextBesideIcon)
        _dock(main, bar, category, bars)
        bars[category] = bar
    return bars


def _is_on(entry):
    try:
        return bool(rt.execute("try (({}) == true) catch (false)".format(entry["toggle"])))
    except Exception:
        return False


def _icon(entry, key):
    name = entry.get(key) or entry.get("icon")
    path = os.path.join(entry["_folder"], name or "")
    return QtGui.QIcon(path) if name and os.path.isfile(path) else None


def _show_state(entry, action):
    on = _is_on(entry)
    # A click already changes isChecked() by itself, so the icon is compared on its own.
    if action.isChecked() != on or getattr(action, "_dim_state", None) != on:
        action.setChecked(on)
        icon = _icon(entry, "icon_on" if on else "icon_off")
        if icon is not None:
            action.setIcon(icon)
        action._dim_state = on


def _sync_toggles():
    for macro, (entry, action) in list(_state.toggles.items()):
        try:
            _show_state(entry, action)
        except RuntimeError:  # action deleted
            _state.toggles.pop(macro, None)


def _run_macro(entry, action):
    if entry.get("always_on"):
        action.setChecked(True)  # pressed look only: it can never be switched off
    try:
        rt.macros.run(entry.get("category", "DIM Tools"), entry["macro"])
    except Exception as exc:
        print("[DIM Tools toolbar] %s: %s" % (entry.get("macro"), exc))
    if entry.get("toggle"):
        _show_state(entry, action)


class _RightClick(QtCore.QObject):
    """Runs the "right_click" expression of one button and keeps the click from
    reaching 3ds Max, so its own toolbar menu does not open as well."""

    def __init__(self, button, entry):
        super().__init__(button)
        self.entry = entry
        button.installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QtCore.QEvent.ContextMenu:
            event.accept()
            # After this event is finished: the expression may open a window.
            QtCore.QTimer.singleShot(0, self.run)
            return True
        if kind in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonRelease,
                    QtCore.QEvent.MouseButtonDblClick) and event.button() == QtCore.Qt.RightButton:
            event.accept()
            return True
        return False

    def run(self):
        try:
            rt.execute(self.entry["right_click"])
        except Exception as exc:
            print("[DIM Tools toolbar] %s (right click): %s" % (self.entry.get("macro"), exc))


def refresh():
    """Rebuild the toolbars from the installed tools, in NN order on each one."""
    entries = read_entries()
    bars = _toolbars({bar_of(entry) for entry in entries})
    for bar in bars.values():
        for action in list(bar.actions()):
            if action.objectName().startswith("DIMTools_"):
                bar.removeAction(action)
                action.deleteLater()
    used = set()
    _state.actions = {}
    _state.toggles = {}
    for entry in entries:
        category = bar_of(entry)
        bar = bars[category]
        if entry.get("widget_module"):
            manager = getattr(sys.modules.get(entry["widget_module"]), "manager", None)
            widget_action = getattr(manager, "action", None)
            if widget_action is not None and not getattr(manager, "closed", False):
                try:
                    for other in bars.values():
                        other.removeAction(widget_action)
                    bar.addAction(widget_action)
                    used.add(category)
                    _state.actions[entry["macro"]] = widget_action
                except RuntimeError:
                    pass
            continue
        action = QAction(entry.get("label", entry["macro"]), bar)
        action.setObjectName("DIMTools_" + entry["macro"])
        icon_file = os.path.join(entry["_folder"], entry.get("icon", ""))
        if entry.get("icon") and os.path.isfile(icon_file):
            action.setIcon(QtGui.QIcon(icon_file))
        action.setToolTip(entry.get("tooltip", entry.get("label", "")))
        if entry.get("always_on"):
            action.setCheckable(True)
            action.setChecked(True)
        elif entry.get("toggle"):
            action.setCheckable(True)
            _show_state(entry, action)
            _state.toggles[entry["macro"]] = (entry, action)
        action.triggered.connect(lambda checked=False, e=entry, a=action: _run_macro(e, a))
        bar.addAction(action)
        if entry.get("right_click"):
            button = bar.widgetForAction(action)
            if button is not None:
                _RightClick(button, entry)  # owned by the button
        _state.actions[entry["macro"]] = action
        used.add(category)
    for category, bar in bars.items():
        bar.setVisible(category in used)
    timer = getattr(_state, "timer", None)
    if timer is not None:  # it may belong to an older version of this file
        timer.stop()
        timer.deleteLater()
        _state.timer = None
    if _state.toggles:
        timer = QtCore.QTimer(QtWidgets.QApplication.instance())
        timer.setInterval(1500)
        timer.timeout.connect(_sync_toggles)
        timer.start()
        _state.timer = timer
    return len(_state.actions)


def refresh_when_ready(attempt=0):
    # At start-up the main window may not be ready: retry a few times.
    try:
        refresh()
    except Exception as exc:
        if attempt < 10:
            QtCore.QTimer.singleShot(1500, lambda: refresh_when_ready(attempt + 1))
        else:
            print("[DIM Tools toolbar] could not build the toolbars: %s" % exc)


refresh_when_ready()
