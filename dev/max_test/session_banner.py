"""Manager with a (faked) newer DIM Hub: the update banner sits in the tab row.
Saves out/manager_banner.png. Nothing is downloaded or installed."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402


def body(r):
    import dimhub
    h = T.hub()
    real = dict(h.catalog.get("runtime") or {})
    h.catalog["runtime"] = dict(real, version="9.9.9", url="file:///none")
    try:
        mgr = dimhub.open_manager(tab="discover")
        mgr.refresh_view()
        T.pump(2)
        r.check("banner shown", mgr.banner.isVisible())
        tabs = mgr.tab_buttons["updates"]
        same_row = abs(mgr.banner.mapTo(mgr, mgr.banner.rect().center()).y() - tabs.mapTo(mgr, tabs.rect().center()).y()) < 12
        r.check("banner is in the tab row", same_row)
        right = mgr.banner.mapTo(mgr, mgr.banner.rect().topLeft()).x() > tabs.mapTo(mgr, tabs.rect().topRight()).x()
        r.check("banner is right of the tabs", right)
        mgr.grab().save(os.path.join(T.OUT, "manager_banner.png"))
        mgr.close()
    finally:
        h.catalog["runtime"] = real


T.guarded("session_banner", body)
