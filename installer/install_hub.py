"""Copies the DIM Hub runtime into <userScripts>/DIM_Hub, adds the startup
loader, then starts the Hub and opens the Manager. Re-running it upgrades in place."""

import os
import shutil
import sys

from pymxs import runtime as rt

HERE = os.path.dirname(os.path.abspath(__file__))
USER_SCRIPTS = str(rt.getDir(rt.Name("userScripts")))
ROOT = os.path.join(USER_SCRIPTS, "DIM_Hub")
RUNTIME = os.path.join(ROOT, "runtime")

# Forget any previously imported copy so the new files are the ones loaded.
for name in list(sys.modules):
    if name == "dimhub" or name.startswith("dimhub."):
        del sys.modules[name]

if not os.path.isdir(ROOT):
    os.makedirs(ROOT)
shutil.rmtree(RUNTIME, ignore_errors=True)
shutil.copytree(os.path.join(HERE, "runtime"), RUNTIME, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

startup_dir = os.path.join(USER_SCRIPTS, "startup")
if not os.path.isdir(startup_dir):
    os.makedirs(startup_dir)
shutil.copyfile(os.path.join(HERE, "dimhub_startup.ms"), os.path.join(startup_dir, "dimhub_startup.ms"))

if RUNTIME not in sys.path:
    sys.path.insert(0, RUNTIME)
import dimhub  # noqa: E402

dimhub.after_install()
