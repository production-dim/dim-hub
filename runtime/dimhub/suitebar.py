"""The shared DIM Tools toolbars, one per category (categories.py), are the single owner
of every DIM tool button, in NN order.

They are built by DIM_Tools_Toolbar.py from the DIM Tools suite: it makes one
button per <userScripts>/DIM_Tools/<Tool>/toolbar_entry.json, sorted by "order".
Installer-kind tools write their own entry (their Instalar.ms does it). For
single-file tools DIM Hub writes one in DIM_Tools/_hub_<id>/ that runs the tool's
DIM Hub macro. The DIM Hub toolbar keeps only the DIM Hub button.

A copy of DIM_Tools_Toolbar.py ships in dimhub/shared/; the newest version of the
installed copy and ours wins, the same rule the tool installers follow.
"""

import json
import os
import re
import shutil

from . import categories, host, log, paths
from .version import MACRO_CATEGORY

HUB_PREFIX = "_hub_"
BAR_FILE = "DIM_Tools_Toolbar.py"
STARTUP_FILE = "DIM_Tools_Toolbar_Startup.ms"
_SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared", BAR_FILE)


def suite_dir():
    if host.IN_MAX:
        return os.path.join(host.max_dir("userScripts"), "DIM_Tools")
    return os.path.join(paths.hub_root(), "_userScripts", "DIM_Tools")


def bar_path():
    return os.path.join(suite_dir(), "_Toolbar", BAR_FILE)


def startup_path():
    if host.IN_MAX:
        return os.path.join(host.max_dir("userStartupScripts"), STARTUP_FILE)
    return os.path.join(paths.hub_root(), "_startup", STARTUP_FILE)


def entry_dir(pkg_id):
    return os.path.join(suite_dir(), HUB_PREFIX + pkg_id)


def _version_of(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            m = re.search(r'^TOOLBAR_VERSION = "([^"]+)"', fh.read(), re.M)
    except OSError:
        return (0,)
    return tuple(int(x) for x in re.findall(r"\d+", m.group(1))) if m else (0,)


def ensure_toolbar():
    """Install (or upgrade) the shared toolbar module and its start-up loader."""
    dst = bar_path()
    if not os.path.isfile(dst) or _version_of(_SHIPPED) > _version_of(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.isfile(dst):
            shutil.copyfile(dst, dst + ".previous")
        shutil.copyfile(_SHIPPED, dst)
        log.info("DIM Tools toolbar module installed: " + dst)
    startup = startup_path()
    if not os.path.isfile(startup):
        os.makedirs(os.path.dirname(startup), exist_ok=True)
        with open(startup, "w", encoding="utf-8") as fh:
            fh.write('-- DIM Tools suite: shared toolbar\npython.ExecuteFile @"{}"\n'.format(dst))
    return dst


def ensure_toolbar_upgraded():
    """ensure_toolbar(), returning True if it installed a newer module."""
    before = _version_of(bar_path())
    ensure_toolbar()
    return _version_of(bar_path()) != before


def entries():
    """Every toolbar_entry.json under DIM_Tools (all tools, not only DIM Hub's)."""
    out = []
    root = suite_dir()
    if not os.path.isdir(root):
        return out
    for name in os.listdir(root):
        path = os.path.join(root, name, "toolbar_entry.json")
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8-sig") as fh:
                    data = json.load(fh)
                data["_folder"] = name
                out.append(data)
            except Exception:  # noqa: BLE001
                log.warn("Unreadable toolbar entry: " + path)
    out.sort(key=lambda e: (int(e.get("order", 99)), e.get("label", "")))
    return out


def write_entry(pkg_id, macro, name, version, icon, order, category=""):
    """Button for a DIM Hub single-file tool. Returns True if anything changed."""
    folder = entry_dir(pkg_id)
    os.makedirs(folder, exist_ok=True)
    data = {
        "order": 99 if order is None else int(order),
        "macro": macro,
        "category": MACRO_CATEGORY,
        "label": name,
        "tooltip": "{} v{} (DIM Hub)".format(name, version),
        "icon": "icon.png" if icon and os.path.isfile(icon) else "",
        "version": version,
        "hub_id": pkg_id,
    }
    if category in categories.CATEGORIES:
        data["bar"] = category   # otherwise the toolbar module places it by its macro
    path = os.path.join(folder, "toolbar_entry.json")
    text = json.dumps(data, indent=2)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            same = fh.read() == text
    except OSError:
        same = False
    if data["icon"]:
        shutil.copyfile(icon, os.path.join(folder, "icon.png"))
    if same:
        return False
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def remove_entry(pkg_id):
    folder = entry_dir(pkg_id)
    if os.path.isdir(folder):
        shutil.rmtree(folder, ignore_errors=True)
        return True
    return False


def hub_entry_ids():
    root = suite_dir()
    if not os.path.isdir(root):
        return []
    return [n[len(HUB_PREFIX):] for n in os.listdir(root) if n.startswith(HUB_PREFIX)]


def refresh():
    """Rebuild the DIM Tools toolbar now (in Max). When no DIM tool is left, the
    start-up loader is removed, as the tool uninstallers do."""
    remaining = entries()
    if not remaining:
        startup = startup_path()
        if os.path.isfile(startup):
            os.remove(startup)
    if not host.IN_MAX:
        return len(remaining)
    path = bar_path()
    if not os.path.isfile(path):
        return len(remaining)
    try:
        import runpy
        runpy.run_path(path, run_name="dim_tools_toolbar")
    except Exception:  # noqa: BLE001
        log.error("DIM Tools toolbar refresh failed")
    return len(remaining)
