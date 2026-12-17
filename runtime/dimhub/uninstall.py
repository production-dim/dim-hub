"""Removes DIM Hub from this 3ds Max. Tool settings in usermacros (*_settings.json)
are left alone; .max scenes are never touched."""

import os
import shutil

from . import host, log, macros, paths, toolbar


def run(hub=None):
    log.info("Uninstall requested")
    toolbar.remove()
    macros.remove_all()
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
