"""Folder layout.

Inside 3ds Max:
    <getDir #userScripts>/DIM_Hub/
        runtime/dimhub/      this package
        packages/<id>/       one folder per installed tool
        data/                settings.json, installed.json, catalog cache
        cache/               downloads, catalog icons, generated glyphs
        logs/dimhub.log
Outside Max the same tree is created under DIMHUB_DEV_ROOT (or <project>/_dev_root).
"""

import os

from . import host

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def hub_root():
    if host.IN_MAX:
        return os.path.join(host.max_dir("userScripts"), "DIM_Hub")
    return os.environ.get("DIMHUB_DEV_ROOT") or os.path.join(_PROJECT_ROOT, "_dev_root")


def _ensure(path):
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


def runtime_dir():
    return os.path.join(hub_root(), "runtime")


def packages_dir():
    return _ensure(os.path.join(hub_root(), "packages"))


def package_dir(pkg_id):
    return os.path.join(packages_dir(), pkg_id)


def data_dir():
    return _ensure(os.path.join(hub_root(), "data"))


def cache_dir(*sub):
    return _ensure(os.path.join(hub_root(), "cache", *sub))


def logs_dir():
    return _ensure(os.path.join(hub_root(), "logs"))


def user_macros_dir():
    if host.IN_MAX:
        return host.max_dir("userMacros")
    return _ensure(os.path.join(hub_root(), "_usermacros"))


def startup_script():
    if host.IN_MAX:
        return os.path.join(host.max_dir("userScripts"), "startup", "dimhub_startup.ms")
    return os.path.join(hub_root(), "_startup", "dimhub_startup.ms")


def fwd(path):
    """Forward-slash path, safe inside MAXScript strings and QSS url()."""
    return path.replace("\\", "/")
