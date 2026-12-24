"""Session 2 (after a restart): buttons came back once and in order; uninstall both."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402
from pymxs import runtime as rt  # noqa: E402


def body(r):
    from dimhub import suitebar
    h = T.hub()
    T.wait_for(lambda: T.SINGLE_BTN in T.tool_buttons(), 20)
    r.line("after restart: registry={} buttons={}".format(sorted(h.registry), T.tool_buttons()))
    r.check(T.SINGLE + " button back after restart, once", T.tool_buttons().count(T.SINGLE_BTN) == 1, T.tool_buttons())
    r.check(T.INSTALLER + " button back after restart, once", T.tool_buttons().count(T.INSTALLER_BTN) == 1, T.tool_buttons())
    T.common_checks(r)

    r.line("-- uninstall single-file")
    r.check("uninstall " + T.SINGLE, h.uninstall(T.SINGLE) is True)
    T.pump(1)
    r.check("its button is gone", T.SINGLE_BTN not in T.tool_buttons(), T.tool_buttons())
    r.check("its macro file is gone", not os.path.isfile(os.path.join(rt.getDir(rt.Name("userMacros")), "DIMHub_dim_planter_builder.mcr")))
    r.check("its package folder is gone", not os.path.isdir(os.path.join(os.path.dirname(h.settings.path), "..", "packages", T.SINGLE)))

    r.line("-- uninstall installer tool (runs its Desinstalar.ms)")
    r.check("uninstall " + T.INSTALLER, h.uninstall(T.INSTALLER) is True)
    T.pump(1)
    r.check("its button is gone", T.INSTALLER_BTN not in T.tool_buttons(), T.tool_buttons())
    r.check("its files are gone", not os.path.isdir(os.path.join(suitebar.suite_dir(), "DIM_Auto_Collect")))
    r.check("its start-up script is gone", not os.path.isfile(os.path.join(rt.getDir(rt.Name("userStartupScripts")), "DIM_Auto_Collect_Startup.ms")))
    r.check("its macro file is gone", not os.path.isfile(os.path.join(rt.getDir(rt.Name("userMacros")), "DIM_Auto_Collect.mcr")))
    r.check("removed from the DIM Hub registry", T.INSTALLER not in h.registry and T.SINGLE not in h.registry, sorted(h.registry))
    T.common_checks(r)


T.guarded("session2", body)
