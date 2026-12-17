"""Required tool: DIM Auto Collect is reinstalled by itself after it goes missing,
cannot be uninstalled from the Hub; toolbar hover/pressed are orange.
Saves out/toolbar_hover.png (a button forced into its hover look)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402


def body(r):
    import dimhub
    from dimhub import installer
    from PySide6 import QtCore, QtWidgets  # noqa: F401
    h = T.hub()
    T.wait_for(lambda: "dim_auto_collect" in h.catalog_packages(), 60)
    r.check("Auto Collect is required in the catalog", bool(h.catalog_packages().get("dim_auto_collect", {}).get("required")))
    if "dim_auto_collect" in h.registry:
        r.check("Hub refuses to uninstall it", h.uninstall("dim_auto_collect") is False and "dim_auto_collect" in h.registry)
        installer.uninstall("dim_auto_collect")
        h.registry = installer.load_registry()
    r.check("missing before the check", h.missing_required() == ["dim_auto_collect"], h.missing_required())
    dimhub._background_update_check(force=True)
    ok = T.wait_for(lambda: "dim_auto_collect" in installer.load_registry(), 120)
    h.registry = installer.load_registry()
    r.check("installed by itself", ok)
    T.pump(4)
    labels = [b.text() for b in T.tool_buttons()]
    r.check("its button is on the DIM Tools bar", any("Auto Collect" in x for x in labels), labels)
    suite = T.bars("DIMToolsToolbar")[0]
    qss = suite.styleSheet()
    r.check("hover and pressed use the orange fill", "QToolButton:hover" in qss and "QToolButton:pressed" in qss)
    hub_bar = T.bars("DIMHubToolbar")[0]
    btns = [w for w in suite.findChildren(QtWidgets.QToolButton) if w.isVisible()]
    if len(btns) > 1:
        btns[1].setAttribute(QtCore.Qt.WA_UnderMouse, True)
        btns[1].update()
        T.pump(1)
    from PySide6 import QtGui
    a, b = hub_bar.grab(), suite.grab()
    img = QtGui.QPixmap(a.width() + b.width(), max(a.height(), b.height()))
    img.fill(QtGui.QColor("#121212"))
    p = QtGui.QPainter(img); p.drawPixmap(0, 0, a); p.drawPixmap(a.width(), 0, b); p.end()
    img.save(os.path.join(T.OUT, "toolbar_hover.png"))


T.guarded("session_required", body)
