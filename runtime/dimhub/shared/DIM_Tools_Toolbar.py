# DIM_Tools_Toolbar.py
# DIM Studio - DIM Tools suite - shared "DIM Tools" toolbar
# Version 1.2.0 (2026-12-17): on/off buttons ("toggle" in toolbar_entry.json)
# Version 1.1.0 (2026-12-17): buttons always show icon and name
#
# One toolbar for the whole suite. Every installed tool leaves a toolbar_entry.json
# in (getDir #userScripts)\DIM_Tools\<Tool>\ and this module builds the bar from
# those files, sorted by "order" (the NN number of the tool). Uninstalling a tool
# removes its folder, so its button disappears on the next refresh.
# Shipped inside every tool package; the installer keeps the newest copy.
#
# toolbar_entry.json: order, macro, category, label, tooltip, icon, version, and optional
#   always_on  true: the button always looks pressed (tool cannot be switched off)
#   toggle     MAXScript expression that returns true while the tool is ON; the button
#              shows that state (pressed = ON) and follows it when changed elsewhere
#   icon_on / icon_off   icons for the two states of a toggle button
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

TOOLBAR_VERSION = "1.2.0"
TOOLBAR_NAME = "DIMToolsToolbar"
TOOLBAR_TITLE = "DIM Tools"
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


def _toolbar():
    main = qtmax.GetQMaxMainWindow()
    bar = main.findChild(QtWidgets.QToolBar, TOOLBAR_NAME)
    if bar is None:
        bar = QtWidgets.QToolBar(TOOLBAR_TITLE, main)
        bar.setObjectName(TOOLBAR_NAME)
        bar.setIconSize(QtCore.QSize(24, 24))
        main.addToolBar(QtCore.Qt.TopToolBarArea, bar)
    # Icon and name on every button (DIM Hub may restyle the bar to match its theme).
    bar.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
    return bar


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
    if action.isChecked() != on or not hasattr(action, "_dim_state"):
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


def refresh():
    """Rebuild the DIM Tools toolbar from the installed tools, in NN order."""
    bar = _toolbar()
    for action in list(bar.actions()):
        if action.objectName().startswith("DIMTools_"):
            bar.removeAction(action)
            action.deleteLater()
    _state.actions = {}
    _state.toggles = {}
    for entry in read_entries():
        if entry.get("widget_module"):
            manager = getattr(sys.modules.get(entry["widget_module"]), "manager", None)
            widget_action = getattr(manager, "action", None)
            if widget_action is not None and not getattr(manager, "closed", False):
                try:
                    bar.removeAction(widget_action)
                    bar.addAction(widget_action)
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
        _state.actions[entry["macro"]] = action
    bar.setVisible(bool(_state.actions))
    timer = getattr(_state, "timer", None)
    if _state.toggles and timer is None:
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
            print("[DIM Tools toolbar] could not build the toolbar: %s" % exc)


refresh_when_ready()
