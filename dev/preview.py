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
from dimhub import categories, hub as hubmod, installer, suitebar, toolbar  # noqa: E402
from dimhub.qt import QtCore, QtWidgets, Qt  # noqa: E402

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
hub = dimhub.get_hub()
hub.runner = hubmod.run_sync
hub.settings.set("Updates", "CatalogUrl", str(PROJECT / "dist" / "catalog.local.json"))

errors = []
hub.notify.connect(lambda level, msg: errors.append(msg) if level == "error" else None)
hub.refresh()
assert hub.online, "local catalog did not load"
for pid in ("viewport_capture", "viewport_recorder", "scn_layer_organizer", "vt_dim_exporter", "dim_planter_builder",
            "dim_auto_collect"):
    hub.install(pid)
assert not errors, errors

# Installer kind (outside Max its Instalar.ms is not run; the package and registry are checked).
ac = hub.registry["dim_auto_collect"]
assert ac["kind"] == "installer" and ac["order"] == 0 and ac["install_dir"] == "DIM_Auto_Collect", ac
assert (DEV_ROOT / "packages" / "dim_auto_collect" / "Fuentes" / "Instalar.ms").is_file()
assert not (DEV_ROOT / "_usermacros" / "DIMHub_dim_auto_collect.mcr").exists(), "installer tools bring their own macro"

# Single-file tools get one button each on the shared DIM Tools toolbar, in NN order.
assert (DEV_ROOT / "_userScripts" / "DIM_Tools" / "_Toolbar" / "DIM_Tools_Toolbar.py").is_file()
assert (DEV_ROOT / "_startup" / "DIM_Tools_Toolbar_Startup.ms").is_file()
bar_ids = [e["hub_id"] for e in suitebar.entries()]
assert bar_ids == ["vt_dim_exporter", "dim_planter_builder", "scn_layer_organizer", "viewport_capture", "viewport_recorder"], bar_ids
assert [e["bar"] for e in suitebar.entries()] == ["Modeling", "Modeling", "Utilities", "Camera", "Camera"]
assert set(v["category"] for v in hub.discover()) == set(categories.CATEGORIES)
assert hub.toolbar_order()[0] == "dim_auto_collect" and hub.toolbar_order()[-1] == "viewport_recorder", hub.toolbar_order()
hub.install("dim_planter_builder")   # reinstall: still one entry
assert [e["hub_id"] for e in suitebar.entries()].count("dim_planter_builder") == 1

# Tools taken off the Hub: their leftovers go on the next catalog check, other files stay.
left = DEV_ROOT / "_userScripts" / "DIM_Tools" / "DIM_Prune_Scene"
left.mkdir(parents=True)
(left / "toolbar_entry.json").write_text('{"order": 20, "macro": "DIM_Prune_Scene", "label": "DIM Prune Scene"}')
macro_dir = DEV_ROOT / "_usermacros"
for name in ("DIM_Prune_Scene.mcr", "PruneScene.mcr"):   # the second one is the author's
    (macro_dir / name).write_text("--")
reg = installer.load_registry()
reg["dim_prune_scene"] = dict(reg["dim_auto_collect"], name="DIM Prune Scene", install_dir="DIM_Prune_Scene", order=20)
reg["mapping_tool"] = dict(reg["viewport_capture"], name="Mapping Tool", order=7)
installer.save_registry(reg)
hub.registry = installer.load_registry()
before = [e["_folder"] for e in suitebar.entries()]
hub.refresh()
assert not left.exists() and not (macro_dir / "DIM_Prune_Scene.mcr").exists() and (macro_dir / "PruneScene.mcr").exists()
assert not {"dim_prune_scene", "mapping_tool"} & set(hub.registry) and len(hub.registry) == 6, list(hub.registry)
assert [e["_folder"] for e in suitebar.entries()] == [f for f in before if f != "DIM_Prune_Scene"]
assert hub.remove_retired() == [] and installer.remove_retired({"id": "x", "install_dir": "../x"}) is False

# Uninstall + reinstall of the installer tool.
assert hub.uninstall("dim_auto_collect") is False and "dim_auto_collect" in hub.registry   # required: stays
installer.uninstall("dim_auto_collect")
hub.registry = installer.load_registry()
assert "dim_auto_collect" not in hub.registry and not (DEV_ROOT / "packages" / "dim_auto_collect").exists()
assert hub.missing_required() == ["dim_auto_collect"], hub.missing_required()
hub.install("dim_auto_collect")
assert hub.missing_required() == []
assert hub.registry["dim_auto_collect"]["kind"] == "installer"
assert not errors, errors

# Fake an older installed version so the Updates tab has something to show.
reg = installer.load_registry()
reg["dim_planter_builder"]["version"] = "0.9.0"
installer.save_registry(reg)
hub.registry = installer.load_registry()
hub.set_hidden("scn_layer_organizer", True)
assert "scn_layer_organizer" not in [e["hub_id"] for e in suitebar.entries()], "hidden tools leave the DIM Tools toolbar"
hub.set_hidden("scn_layer_organizer", False)
assert "scn_layer_organizer" in [e["hub_id"] for e in suitebar.entries()]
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
assert len(hub.new_tools()) == len(hub.catalog_packages()) - len(hub.registry), [v["id"] for v in hub.new_tools()]
notice = UpdateNotice(_theme.get("dim-orange"), hub.updates(), hub.new_tools(), None)
snap(notice, "00_update_notification")
snap(toolbar.build(hub), "00_toolbar_with_pending")

mgr = ManagerWindow(hub)
mgr.select_tab("installed")
snap(mgr, "01_installed", (1120, 810))
mgr.select_tab("discover")
snap(mgr, "02_discover", (1120, 810))
mgr.category._pick("Camera")
assert {c.view["id"] for c in mgr.findChildren(QtWidgets.QFrame) if hasattr(c, "view")} <= {"viewport_capture", "viewport_recorder", "dim_cam_explorer", "dim_composition_guides"}
snap(mgr, "02b_discover_camera", (1120, 810))
mgr.category._pick(None)
mgr.select_tab("updates")
snap(mgr, "03_updates", (1120, 810))
# Fake a newer DIM Hub in the catalog to show the update banner in the tab row.
_rt = dict(hub.catalog.get("runtime") or {})
hub.catalog["runtime"] = dict(_rt, version="9.9.9", url="file:///none")
mgr.select_tab("discover")
assert mgr.banner.isVisibleTo(mgr), "update banner hidden"
snap(mgr, "03b_runtime_update_banner", (1120, 810))
hub.catalog["runtime"] = _rt
mgr.select_tab("updates")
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
# Removing a tool removes its button; uninstalling DIM Hub's buttons leaves other tools' entries alone.
hub.uninstall("viewport_recorder")
assert "viewport_recorder" not in [e["hub_id"] for e in suitebar.entries()]
print("OK")
