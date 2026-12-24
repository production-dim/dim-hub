"""The category toolbars, outside 3ds Max: a real QMainWindow with pretend qtmax and pymxs.

    python dev/toolbar_test.py       -> dev/screens/toolbars_*.png, ends with OK

Checks the move from the single DIM Tools toolbar (1.x) in the same session, with the tools'
old toolbar_entry.json (no "bar"), then the updated ones; no duplicates; empty bars hidden;
DIM Hub's docking order; and that a bar the user moved stays where it is.
"""
import json
import os
import pathlib
import runpy
import shutil
import sys
import tempfile
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

PROJECT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = PROJECT.parent / "dim_tools"
SHOTS = PROJECT / "dev" / "screens"
SHOTS.mkdir(parents=True, exist_ok=True)
NEW = PROJECT / "runtime" / "dimhub" / "shared" / "DIM_Tools_Toolbar.py"
root = pathlib.Path(tempfile.mkdtemp())
os.environ["DIMHUB_DEV_ROOT"] = str(root / "hub")
sys.path.insert(0, str(PROJECT / "runtime"))

app = QtWidgets.QApplication([])
main = QtWidgets.QMainWindow()
main.resize(1900, 300)
main.setCentralWidget(QtWidgets.QWidget())
rt = types.SimpleNamespace(getDir=lambda _n: str(root), Name=lambda n: n, execute=lambda _s: False,
                           macros=types.SimpleNamespace(run=lambda *_a: None))
sys.modules["pymxs"] = types.SimpleNamespace(runtime=rt)
sys.modules["qtmax"] = types.SimpleNamespace(GetQMaxMainWindow=lambda: main)

from dimhub import categories, host, settings, toolbar  # noqa: E402
host.main_window = lambda: main

cfg = json.loads((PROJECT / "packaging" / "tools.json").read_text(encoding="utf-8"))["tools"]


def pump():
    for _ in range(8):
        app.processEvents()


def install(tool, old=False):
    folder = root / "DIM_Tools" / tool["id"]
    folder.mkdir(parents=True, exist_ok=True)
    src = TOOLS / tool["source"] / "Fuentes"
    if (src / "toolbar_entry.json").is_file():
        entry = json.loads((src / "toolbar_entry.json").read_text())
        for svg in (src / "Iconos").glob("*.svg"):
            shutil.copy(svg, folder)
    else:
        base = [p for p in (TOOLS / "Z_SCRIPTS_ICONS").glob("*.png")
                if p.name.startswith(next((TOOLS / tool["source"] / "SourceCode").glob("*.py")).stem)][0]
        shutil.copy(base, folder / "icon.png")
        entry = {"order": tool["order"], "macro": "DIMHub_" + tool["id"], "label": tool["name"], "icon": "icon.png", "bar": tool["category"]}
    if old:
        entry.pop("bar")
    (folder / "toolbar_entry.json").write_text(json.dumps(entry))


def bars():
    return {c: main.findChildren(QtWidgets.QToolBar, n) for c, n in categories.BAR_NAMES.items()}


def check(tools, where):
    pump()
    for category, found in bars().items():
        want = [t for t in sorted(tools, key=lambda t: t["order"]) if t["category"] == category]
        assert len(found) == 1 or not want, (where, category, len(found))
        for bar in found:
            names = [a.text() for a in bar.actions()]
            assert names == [t["name"] for t in want], (where, category, names)
            assert bar.isVisible() == bool(want), (where, category, "visible", bar.isVisible())
            assert bar.windowTitle() == "DIM " + category


# DIM Multi Assign owns a widget instead of a button.
manager = types.SimpleNamespace(closed=False, action=QtWidgets.QWidgetAction(main))
manager.action.setText("DIM Multi Assign")
manager.action.setDefaultWidget(QtWidgets.QComboBox())
sys.modules["axel_multi_assign_state"] = types.SimpleNamespace(manager=manager)

main.show()
other = main.addToolBar("Main Toolbar")
other.setObjectName("MainToolbar")
other.addAction("3ds Max")
main.addToolBarBreak()

# 1. The single toolbar of 1.x, as it is on the workstations today.
for t in cfg:
    install(t, old=True)
if len(sys.argv) > 1:   # path of a 1.x DIM_Tools_Toolbar.py
    runpy.run_path(sys.argv[1])
    pump()
    single = main.findChild(QtWidgets.QToolBar, "DIMToolsToolbar")
    assert len(single.actions()) == len(cfg) and len(main.findChildren(QtWidgets.QToolBar)) == 2
# 2. The new module with the old entries, then with the updated tools.
runpy.run_path(str(NEW))
check(cfg, "old entries")
if len(sys.argv) > 1:   # the old bar is in the middle: the new ones go around it, even without DIM Hub
    spots = [(b[0].y(), b[0].x()) for b in bars().values()]
    assert list(bars()) == ["Utilities", "Modeling", "Materials", "Camera"] and spots == sorted(spots), spots
for t in cfg:
    install(t)
for _ in range(2):
    runpy.run_path(str(NEW))
    check(cfg, "new entries")

# 3. DIM Hub docks them after its button, in category order.
hub = types.SimpleNamespace(settings=settings.Settings(), updates=lambda: [], new_tools=lambda: [],
                            runtime_update=lambda: None, runtime_staged=False)
for size, title in (("large", "none"), ("medium", "name")):
    hub.settings.set("Toolbar", "ButtonSize", size)
    hub.settings.set("Toolbar", "TitleMode", title)
    toolbar.refresh(hub)
    pump()
    main.grab().save(str(SHOTS / "toolbars_{}_{}.png".format(size, title)))
    order = [toolbar._bar] + [b[0] for b in bars().values()]
    shot = main.grab().toImage()   # same black on every bar
    base = {shot.pixelColor(b.geometry().right() - 1, b.y() + 1).name() for b in order}
    assert base == {"#121212"}, base
    spots = [(b.y(), b.x()) for b in order]
    assert spots == sorted(spots) and len(set(y for y, _ in spots)) == 1, (size, spots)
assert toolbar._neighbours(main, toolbar._bar)["next"] == "", "the category bars are not neighbours to remember"

# 4. A bar the user moved stays there when the toolbars are rebuilt.
camera = bars()["Camera"][0]
main.addToolBar(QtCore.Qt.BottomToolBarArea, camera)
runpy.run_path(str(NEW))
toolbar.refresh(hub)
check(cfg, "after moving a bar")
assert main.toolBarArea(camera) == QtCore.Qt.BottomToolBarArea

# 5. Without tools of a category its bar is hidden; it comes back with the first one.
left = [t for t in cfg if t["category"] != "Modeling"]
for t in cfg:
    if t not in left:
        shutil.rmtree(root / "DIM_Tools" / t["id"])
runpy.run_path(str(NEW))
toolbar.refresh(hub)
check(left, "Modeling uninstalled")
again = [t for t in cfg if t["id"] == "dim_floor_tools"]
install(again[0])
runpy.run_path(str(NEW))
toolbar.refresh(hub)
check(left + again, "one Modeling tool back")
for bar in main.findChildren(QtWidgets.QToolBar):
    bar.removeAction(manager.action)   # its uninstaller stops the tool first
shutil.rmtree(root / "DIM_Tools")
runpy.run_path(str(NEW))
check([], "all uninstalled")
shutil.rmtree(root, ignore_errors=True)
print("OK")
