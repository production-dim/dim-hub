"""Session 3 (after a restart): uninstalled tools stay gone, the rest is intact."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubtest as T  # noqa: E402


def body(r):
    h = T.hub()
    T.pump(5)
    r.line("after restart: registry={} buttons={}".format(sorted(h.registry), T.tool_buttons()))
    r.check(T.SINGLE + " did not come back", T.SINGLE_BTN not in T.tool_buttons() and T.SINGLE not in h.registry)
    r.check(T.INSTALLER + " did not come back", T.INSTALLER_BTN not in T.tool_buttons() and T.INSTALLER not in h.registry)
    others = [pid for pid in h.registry if not h.is_hidden(pid)]
    r.check("other DIM Hub tools still have their button",
            all("DIMTools_DIMHub_" + pid in T.tool_buttons() for pid in others), T.tool_buttons())
    T.common_checks(r)


T.guarded("session3", body)
