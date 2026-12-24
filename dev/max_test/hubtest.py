"""Scripted DIM Hub test inside 3ds Max (no clicks needed).

Run with local test mode on (dev/local_test.py on), 3ds Max closed:
    3dsmax.exe -U MAXScript dev\\max_test\\session1.ms   install + reinstall, then quits
    3dsmax.exe -U MAXScript dev\\max_test\\session2.ms   after restart: check, uninstall, quits
    3dsmax.exe -U MAXScript dev\\max_test\\session3.ms   after restart: nothing came back, quits
Each session writes dev/max_test/out/sessionN.txt with PASS/FAIL lines. Dialogs the
tool installers open (messageBox, queryBox) are answered with their default button by
the .ms wrapper and listed in out/dialogs.txt.
"""

import json
import os
import sys
import time
import traceback

from pymxs import runtime as rt
import qtmax
from PySide6 import QtWidgets

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

SINGLE = "dim_planter_builder"          # 03, single-file
INSTALLER = "dim_auto_collect"   # 00, installer kind
SINGLE_BTN = "DIMTools_DIMHub_dim_planter_builder"
INSTALLER_BTN = "DIMTools_DIM_Auto_Collect"


class Report(object):
    def __init__(self, name):
        self.path = os.path.join(OUT, name + ".txt")
        self.fails = 0
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("DIM Hub in-Max test: {}  {}\n".format(name, time.strftime("%Y-%m-%d %H:%M:%S")))

    def line(self, text):
        print("[DIMTEST] " + text)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")

    def check(self, label, ok, detail=""):
        if not ok:
            self.fails += 1
        self.line("{}  {}{}".format("PASS" if ok else "FAIL", label, ("  ({})".format(detail) if detail else "")))
        return ok

    def done(self):
        self.line("RESULT: {}".format("ALL PASSED" if not self.fails else "{} FAILED".format(self.fails)))


def pump(seconds):
    app = QtWidgets.QApplication.instance()
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def wait_for(pred, timeout=60):
    app = QtWidgets.QApplication.instance()
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        try:
            if pred():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.02)
    return False


def main_window():
    return qtmax.GetQMaxMainWindow()


def bars(name):
    return [b for b in main_window().findChildren(QtWidgets.QToolBar, name) if b.parent() is main_window()]


def tool_buttons():
    found = bars("DIMToolsToolbar")
    if not found:
        return []
    return [a.objectName() for a in found[0].actions() if a.objectName().startswith("DIMTools_") and a.isVisible()]


def hub():
    import dimhub
    return dimhub.get_hub()


def call(fn, *args):
    """Run a hub action that reports through a callback; wait for it."""
    box = {}
    fn(*args, callback=lambda *res: box.setdefault("res", res))
    if not wait_for(lambda: "res" in box, 180):
        raise RuntimeError("timed out: {}{}".format(fn.__name__, args))
    return box["res"]


def expected_order():
    from dimhub import suitebar
    return ["DIMTools_" + e["macro"] for e in suitebar.entries()]


def common_checks(r):
    r.check("one DIM Tools toolbar", len(bars("DIMToolsToolbar")) == 1, len(bars("DIMToolsToolbar")))
    r.check("one DIM Hub toolbar", len(bars("DIMHubToolbar")) == 1, len(bars("DIMHubToolbar")))
    hb = bars("DIMHubToolbar")
    if hb:
        widgets = [hb[0].widgetForAction(a) for a in hb[0].actions()]
        names = [w.objectName() for w in widgets if w is not None]
        r.check("DIM Hub toolbar holds only the DIM Hub button", len(names) == 1 and names[0].startswith("hubButton"), names)
    btns = tool_buttons()
    r.check("no duplicate buttons on the DIM Tools toolbar", len(btns) == len(set(btns)), btns)
    r.check("buttons in NN order", btns == expected_order(), "bar={} entries={}".format(btns, expected_order()))
    r.line("buttons now: " + ", ".join(btns))


def guarded(name, body):
    r = Report(name)
    try:
        import dimhub
        r.line("runtime " + dimhub.__version__ + "  catalog " + str(hub().settings.get("Updates", "CatalogUrl")))
        r.check("local test catalog in use", "catalog.local.json" in str(hub().settings.get("Updates", "CatalogUrl")))
        pump(3)  # let DIM Hub start-up timers run
        body(r)
    except Exception:  # noqa: BLE001
        r.check("no exception", False, traceback.format_exc().replace("\n", " | "))
    r.done()
    pump(1)
    rt.quitMax(rt.Name("noPrompt"))
