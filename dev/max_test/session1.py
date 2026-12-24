"""Session 1: install one single-file tool and one installer tool, then reinstall both."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402
from pymxs import runtime as rt  # noqa: E402


def body(r):
    from dimhub import suitebar
    h = T.hub()
    res = T.call(h.refresh)
    r.check("local catalog loaded", bool(res[0]) and h.online, "{} packages".format(len(h.catalog_packages())))
    r.check("installer tools offered", T.INSTALLER in h.catalog_packages())
    r.line("before: registry={} buttons={}".format(sorted(h.registry), T.tool_buttons()))
    r.check("existing DIM Hub tools moved to the DIM Tools toolbar",
            all("DIMTools_DIMHub_" + pid in T.tool_buttons() for pid in h.registry
                if h.registry[pid].get("kind") != "installer" and not h.is_hidden(pid)), T.tool_buttons())

    ok, err = T.call(h.install, T.SINGLE)
    r.check("install single-file " + T.SINGLE, ok, err)
    r.check("its button shows once", T.tool_buttons().count(T.SINGLE_BTN) == 1, T.tool_buttons())
    r.check("its macro is registered", os.path.isfile(os.path.join(rt.getDir(rt.Name("userMacros")), "DIMHub_dim_planter_builder.mcr")))

    ok, err = T.call(h.install, T.INSTALLER)
    r.check("install installer tool " + T.INSTALLER + " (runs its Instalar.ms)", ok, err)
    reg = h.registry.get(T.INSTALLER, {})
    r.check("registered as installer kind", reg.get("kind") == "installer", reg.get("kind"))
    tool_dir = os.path.join(suitebar.suite_dir(), "DIM_Auto_Collect")
    r.check("its files are installed", os.path.isfile(os.path.join(tool_dir, "toolbar_entry.json")))
    r.check("its button shows once", T.tool_buttons().count(T.INSTALLER_BTN) == 1, T.tool_buttons())
    r.check("no DIM Hub macro for the installer tool",
            not os.path.isfile(os.path.join(rt.getDir(rt.Name("userMacros")), "DIMHub_dim_auto_collect.mcr")))
    T.common_checks(r)

    r.line("-- reinstall both")
    ok1, err1 = T.call(h.install, T.SINGLE)
    ok2, err2 = T.call(h.install, T.INSTALLER)
    r.check("reinstall single-file", ok1, err1)
    r.check("reinstall installer tool", ok2, err2)
    r.check("still one " + T.SINGLE_BTN, T.tool_buttons().count(T.SINGLE_BTN) == 1, T.tool_buttons())
    r.check("still one " + T.INSTALLER_BTN, T.tool_buttons().count(T.INSTALLER_BTN) == 1, T.tool_buttons())
    T.common_checks(r)

    r.line("-- run both from DIM Hub")
    before = {w for w in T.QtWidgets.QApplication.allWidgets() if w.isWindow() and w.isVisible()}
    h.run(T.SINGLE)
    T.pump(2)
    new = [w.windowTitle() for w in T.QtWidgets.QApplication.allWidgets() if w.isWindow() and w.isVisible() and w not in before]
    r.check("Run opens " + T.SINGLE, bool(new), new)
    for w in T.QtWidgets.QApplication.allWidgets():
        if w.isWindow() and w.isVisible() and w not in before:
            w.close()
    errors = []
    h.notify.connect(lambda level, msg: errors.append(msg) if level == "error" else None)
    h.run(T.INSTALLER)
    T.pump(1)
    r.check("Run of the installer tool calls its macro without error", not errors, errors)


T.guarded("session1", body)
