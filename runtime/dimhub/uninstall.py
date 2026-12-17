"""Removes DIM Hub from this 3ds Max. Tool settings in usermacros (*_settings.json)
are left alone; .max scenes are never touched."""

import os
import shutil

from . import host, log, macros, paths, suitebar, toolbar


def run(hub=None):
    log.info("Uninstall requested")
    toolbar.remove()
    macros.remove_all()
    # DIM Hub's buttons on the DIM Tools toolbar go too. Tools installed with their
    # own installer (and their buttons) stay: they work without DIM Hub.
    for pid in suitebar.hub_entry_ids():
        suitebar.remove_entry(pid)
    try:
        suitebar.refresh()
    except Exception:  # noqa: BLE001
        log.error("DIM Tools toolbar refresh failed")
    startup = paths.startup_script()
    if os.path.isfile(startup):
        os.remove(startup)
    root = paths.hub_root()
    shutil.rmtree(root, ignore_errors=True)
    leftover = os.path.isdir(root)
    msg = "DIM Hub was removed from this 3ds Max."
    if leftover:
        msg += "\nSome files were in use and will be removed when you delete:\n" + root
    msg += "\n\nRestart 3ds Max to clear the DIM Hub actions from the Customize UI list."
    host.message_box(msg)
