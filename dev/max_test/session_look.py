"""Toolbar look (after start-up): DIM Tools buttons sit right after the DIM Hub button,
each with icon and name. Saves out/toolbars.png (the two bars side by side)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402
from PySide6 import QtCore, QtGui  # noqa: E402


def body(r):
    T.wait_for(lambda: T.bars("DIMToolsToolbar") and T.bars("DIMHubToolbar"), 30)
    T.pump(14)  # past the last delayed dock attempt
    T.common_checks(r)
    hub_bar, suite = T.bars("DIMHubToolbar")[0], T.bars("DIMToolsToolbar")[0]
    main = T.main_window()
    r.check("same dock edge", main.toolBarArea(hub_bar) == main.toolBarArea(suite))
    r.check("same line", abs(hub_bar.y() - suite.y()) < 4, (hub_bar.geometry(), suite.geometry()))
    gap = suite.x() - (hub_bar.x() + hub_bar.width())
    r.check("DIM Tools bar starts right after the DIM Hub button", 0 <= gap < 16, "gap {} px".format(gap))
    from dimhub import toolbar as tbm
    r.check("tool buttons follow Toolbar > Button size", suite.toolButtonStyle() == tbm.tool_button_style(T.hub().settings), suite.toolButtonStyle())
    hub_btn = [hub_bar.widgetForAction(x) for x in hub_bar.actions() if hub_bar.widgetForAction(x) is not None][0]
    r.check("DIM Hub name sits right of its icon", hub_btn.toolButtonStyle() == QtCore.Qt.ToolButtonTextBesideIcon, hub_btn.toolButtonStyle())
    r.check("DIM Hub icon matches the tool icons", hub_btn.iconSize() == suite.iconSize(), (hub_btn.iconSize(), suite.iconSize()))
    labels = [a.text() for a in suite.actions() if a.objectName().startswith("DIMTools_")]
    r.check("Auto Collect is on the same bar", "DIM Auto Collect" in labels, labels)
    r.line("labels: " + ", ".join(labels))
    a, b = hub_bar.grab(), suite.grab()
    img = QtGui.QPixmap(a.width() + b.width() + 4, max(a.height(), b.height()))
    img.fill(QtGui.QColor("#202020"))
    p = QtGui.QPainter(img)
    p.drawPixmap(0, 0, a)
    p.drawPixmap(a.width() + 4, 0, b)
    p.end()
    img.save(os.path.join(T.OUT, "toolbars.png"))


T.guarded("session_look", body)
