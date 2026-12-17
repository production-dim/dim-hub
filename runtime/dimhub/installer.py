"""Install / update / remove packages and the runtime itself.

Split in two halves on purpose:
  * fetch_package()  - download, verify, extract. Pure Python, safe in a worker thread.
  * activate()       - registry + macroScript. Touches 3ds Max, main thread only.
"""

import datetime
import json
import os
import shutil
import zipfile

from . import catalog, log, macros, paths


# ---------------------------------------------------------------- registry
def _registry_file():
    return os.path.join(paths.data_dir(), "installed.json")


def load_registry():
    try:
        with open(_registry_file(), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_registry(reg):
    tmp = _registry_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(reg, fh, indent=2)
    os.replace(tmp, _registry_file())


def read_manifest(pkg_dir):
    with open(os.path.join(pkg_dir, "manifest.json"), "r", encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- packages
def _safe_extract(zf, dest):
    root = os.path.abspath(dest)
    for member in zf.namelist():
        target = os.path.abspath(os.path.join(dest, member))
        if not target.startswith(root + os.sep) and target != root:
            raise ValueError("Unsafe path in package: " + member)
    zf.extractall(dest)


def fetch_package(pkg, progress=None):
    """Worker thread. Returns the staged folder (packages/<id>.new)."""
    pkg_id = pkg["id"]
    zip_path = os.path.join(paths.cache_dir("downloads"), "{}-{}.zip".format(pkg_id, pkg["version"]))
    catalog.download(pkg["url"], zip_path, progress)
    expected = (pkg.get("sha256") or "").lower()
    if expected and catalog.sha256_of(zip_path) != expected:
        os.remove(zip_path)
        raise ValueError("Checksum mismatch for {} - download is corrupt.".format(pkg_id))

    staged = paths.package_dir(pkg_id) + ".new"
    shutil.rmtree(staged, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as zf:
        _safe_extract(zf, staged)
    manifest = read_manifest(staged)
    if manifest.get("id") != pkg_id:
        raise ValueError("Package id mismatch: {} != {}".format(manifest.get("id"), pkg_id))
    if not os.path.isfile(os.path.join(staged, manifest["entry"])):
        raise ValueError("Entry file missing: " + manifest["entry"])
    os.remove(zip_path)
    return staged


def activate(pkg_id, staged):
    """Main thread. Swap the staged folder in, register, write the macro."""
    final = paths.package_dir(pkg_id)
    old = final + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(final):
        os.replace(final, old)
    os.replace(staged, final)
    shutil.rmtree(old, ignore_errors=True)

    manifest = read_manifest(final)
    reg = load_registry()
    reg[pkg_id] = {
        "name": manifest["name"],
        "version": manifest["version"],
        "author": manifest.get("author", ""),
        "category": manifest.get("category", ""),
        "description": manifest.get("description", ""),
        "entry": manifest["entry"],
        "icon": manifest.get("icon", ""),
        "manuals": manifest.get("manuals", {}),
        "changelog": manifest.get("changelog", []),
        "installed_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    save_registry(reg)
    macros.write_package_macro(pkg_id, manifest["name"], manifest["version"], icon_path(pkg_id, reg[pkg_id]))
    log.info("Installed {} {}".format(pkg_id, manifest["version"]))
    return reg[pkg_id]


def uninstall(pkg_id):
    macros.remove_package_macro(pkg_id)
    shutil.rmtree(paths.package_dir(pkg_id), ignore_errors=True)
    reg = load_registry()
    reg.pop(pkg_id, None)
    save_registry(reg)
    log.info("Removed " + pkg_id)


def icon_path(pkg_id, entry):
    icon = entry.get("icon") if entry else None
    if icon:
        path = os.path.join(paths.package_dir(pkg_id), icon)
        if os.path.isfile(path):
            return path
    return None


def manual_paths(pkg_id, entry):
    out = {}
    for lang, rel in (entry.get("manuals") or {}).items():
        path = os.path.join(paths.package_dir(pkg_id), rel)
        if os.path.isfile(path):
            out[lang] = path
    return out


# ---------------------------------------------------------------- runtime self-update
def fetch_runtime(info):
    """Worker thread. Downloads the runtime zip and stages it as runtime.new."""
    zip_path = os.path.join(paths.cache_dir("downloads"), "runtime-{}.zip".format(info["version"]))
    catalog.download(info["url"], zip_path)
    expected = (info.get("sha256") or "").lower()
    if expected and catalog.sha256_of(zip_path) != expected:
        os.remove(zip_path)
        raise ValueError("Checksum mismatch for the runtime download.")
    staged = paths.runtime_dir() + ".new"
    shutil.rmtree(staged, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as zf:
        _safe_extract(zf, staged)
    if not os.path.isfile(os.path.join(staged, "dimhub", "__init__.py")):
        raise ValueError("Runtime package is incomplete.")
    os.remove(zip_path)
    return staged


def activate_runtime(staged):
    """Swap folders. Modules already imported keep running until Max restarts."""
    current = paths.runtime_dir()
    old = current + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(current):
        os.replace(current, old)
    os.replace(staged, current)
    log.info("Runtime updated; restart 3ds Max to load it.")


def cleanup_leftovers():
    shutil.rmtree(paths.runtime_dir() + ".old", ignore_errors=True)
    for name in os.listdir(paths.packages_dir()):
        if name.endswith((".new", ".old")):
            shutil.rmtree(os.path.join(paths.packages_dir(), name), ignore_errors=True)
