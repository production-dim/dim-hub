"""Render every DIM Hub screen to PNG without 3ds Max and without opening windows.

    python dev/preview.py            -> dev/screens/*.png

Uses a throw-away hub folder (_dev_root), installs packages from
dist/catalog.local.json (run packaging/build.py first) and fakes one update.
"""

import json
import os
import pathlib
import shutil
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
DEV_ROOT = PROJECT / "_dev_root"
OUT = PROJECT / "dev" / "screens"
shutil.rmtree(DEV_ROOT, ignore_errors=True)
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
os.environ["DIMHUB_DEV_ROOT"] = str(DEV_ROOT)
sys.path.insert(0, str(PROJECT / "runtime"))

import dimhub  # noqa: E402
from dimhub import hub as hubmod, installer, toolbar  # noqa: E402
from dimhub.qt import QtCore, QtWidgets, Qt  # noqa: E402

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
hub = dimhub.get_hub()
hub.runner = hubmod.run_sync
hub.settings.set("Updates", "CatalogUrl", str(PROJECT / "dist" / "catalog.local.json"))

errors = []
hub.notify.connect(lambda level, msg: errors.append(msg) if level == "error" else None)
hub.refresh()
assert hub.online, "local catalog did not load"
for pid in ("viewport_capture", "viewport_recorder", "geometry_renamer", "scn_layer_organizer", "vt_dim_exporter", "mapping_tool"):
    hub.install(pid)
assert not errors, errors

# Fake an older installed version so the Updates tab has something to show.
reg = installer.load_registry()
reg["mapping_tool"]["version"] = "0.9.0"
installer.save_registry(reg)
hub.registry = installer.load_registry()
hub.set_hidden("scn_layer_organizer", True)

# Macro + run smoke checks (preview mode only logs the run).
mcr = (DEV_ROOT / "_usermacros" / "DIMHub_viewport_capture.mcr").read_text(encoding="utf-8")
assert 'category:"DIM Hub"' in mcr and "dimhub.run('viewport_capture')" in mcr
hub.run("viewport_capture")


def snap(widget, name, size=None):
    widget.setAttribute(Qt.WA_DontShowOnScreen, True)
    if size:
        widget.resize(*size)
    widget.show()
    for _ in range(5):
        app.processEvents()
    widget.grab().save(str(OUT / (name + ".png")))
    print("  " + name)


from dimhub.ui.manager import ManagerWindow  # noqa: E402
from dimhub.ui.dialogs import DetailsDialog, SettingsDialog, ToolbarDialog, PAGES  # noqa: E402

print("Rendering to " + str(OUT))
from dimhub.ui import theme as _theme  # noqa: E402
from dimhub.ui.notice import UpdateNotice  # noqa: E402
assert len(hub.new_tools()) == 4, [v["id"] for v in hub.new_tools()]
notice = UpdateNotice(_theme.get("dim-orange"), hub.updates(), hub.new_tools(), None)
snap(notice, "00_update_notification")
snap(toolbar.build(hub), "00_toolbar_with_pending")

mgr = ManagerWindow(hub)
mgr.select_tab("installed")
snap(mgr, "01_installed", (1120, 810))
mgr.select_tab("discover")
snap(mgr, "02_discover", (1120, 810))
mgr.category._pick("Capture")
assert {c.view["id"] for c in mgr.findChildren(QtWidgets.QFrame) if hasattr(c, "view")} <= {"viewport_capture", "viewport_recorder"}
snap(mgr, "02b_discover_capture", (1120, 810))
mgr.category._pick(None)
mgr.select_tab("updates")
snap(mgr, "03_updates", (1120, 810))
mgr.search.setText("zzz")
snap(mgr, "04_no_match", (1120, 810))
mgr.search.setText("")

view = next(v for v in hub.installed() if v["id"] == "vt_dim_exporter")
snap(DetailsDialog(hub, view, mgr.t), "05_details")

settings = SettingsDialog(hub)
for i, page in enumerate(PAGES):
    settings.select_page(page)
    snap(settings, "06_settings_{}_{}".format(i, page.lower()))

snap(ToolbarDialog(hub, mgr.t), "07_toolbar_configurator")

bar = toolbar.build(hub)
snap(bar, "08_toolbar_medium")
hub.settings.set("Toolbar", "ButtonSize", "large")
snap(toolbar.build(hub), "09_toolbar_large")
hub.settings.set("Toolbar", "ButtonSize", "medium")

hub.settings.set("Themes", "Manager", "light-studio")
mgr.apply_theme()
mgr.select_tab("installed")
snap(mgr, "10_installed_light_theme", (1120, 810))

print("Installed:", json.dumps({k: v["version"] for k, v in hub.registry.items()}))
print("Updates:", [v["id"] for v in hub.updates()])
print("OK")
