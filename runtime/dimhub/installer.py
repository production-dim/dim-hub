"""Install / update / remove packages and the runtime itself.

Split in two halves on purpose:
  * fetch_package()  - download, verify, extract. Pure Python, safe in a worker thread.
  * activate()       - registry + macroScript. Touches 3ds Max, main thread only.

Package kinds (manifest "kind", default "python"):
  python     one .py run by DIM Hub through a "DIM Hub" macroScript.
  installer  the tool's whole Fuentes/ folder. activate() runs its Instalar.ms inside
             3ds Max (the same installer as the tool's drag-and-drop .mzp), uninstall()
             runs its Desinstalar.ms. The tool owns its own macro, files and button.
"""

import datetime
import json
import os
import re
import shutil
import zipfile

from . import catalog, host, log, macros, paths, suitebar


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
    main = manifest.get("installer") if manifest.get("kind") == "installer" else manifest.get("entry")
    if not main or not os.path.isfile(os.path.join(staged, main)):
        raise ValueError("Package file missing: {}".format(main))
    os.remove(zip_path)
    return staged


def activate(pkg_id, staged, remote=None):
    """Main thread. Swap the staged folder in, register, then either write the DIM Hub
    macro (python kind) or run the tool's own installer (installer kind)."""
    was_installed = pkg_id in load_registry()
    final = paths.package_dir(pkg_id)
    old = final + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(final):
        os.replace(final, old)
    os.replace(staged, final)
    shutil.rmtree(old, ignore_errors=True)

    manifest = read_manifest(final)
    kind = manifest.get("kind", "python")
    order = manifest.get("order", (remote or {}).get("order"))
    if kind == "installer":
        script = os.path.join(final, manifest["installer"])
        log.info("Running installer " + script)
        error = host.run_script(script)
        if error:
            if not was_installed:
                shutil.rmtree(final, ignore_errors=True)
            raise RuntimeError("its installer stopped: " + error.strip())
        # A tool that used to be single-file: its DIM Hub macro and button are replaced.
        macros.remove_package_macro(pkg_id)
        suitebar.remove_entry(pkg_id)

    reg = load_registry()
    reg[pkg_id] = {
        "kind": kind,
        "name": manifest["name"],
        "version": manifest["version"],
        "author": manifest.get("author", ""),
        "category": manifest.get("category", ""),
        "description": manifest.get("description", ""),
        "entry": manifest.get("entry", ""),
        "installer": manifest.get("installer", ""),
        "uninstaller": manifest.get("uninstaller", ""),
        "install_dir": manifest.get("install_dir", ""),
        "toolbar": manifest.get("toolbar"),
        "order": order,
        "icon": manifest.get("icon", ""),
        "manuals": manifest.get("manuals", {}),
        "changelog": manifest.get("changelog", []),
        "installed_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    save_registry(reg)
    if kind != "installer":
        macros.write_package_macro(pkg_id, manifest["name"], manifest["version"], icon_path(pkg_id, reg[pkg_id]))
    log.info("Installed {} {} ({})".format(pkg_id, manifest["version"], kind))
    return reg[pkg_id]


REMOVED, CANCELLED, FILES_LEFT = "removed", "cancelled", "files_left"


def uninstall(pkg_id):
    """Returns REMOVED, CANCELLED (the tool's uninstaller was answered No) or
    FILES_LEFT (installer tool without an uninstaller: only DIM Hub's copy is gone)."""
    entry = load_registry().get(pkg_id) or {}
    result = REMOVED
    if entry.get("kind") == "installer":
        rel = entry.get("uninstaller")
        script = os.path.join(paths.package_dir(pkg_id), rel) if rel else ""
        if script and os.path.isfile(script):
            log.info("Running uninstaller " + script)
            error = host.run_script(script)
            if error:
                raise RuntimeError("its uninstaller stopped: " + error.strip())
            folder = entry.get("install_dir")
            if host.IN_MAX and folder and os.path.isdir(os.path.join(suitebar.suite_dir(), folder)):
                log.info("Uninstall of {} cancelled in its uninstaller".format(pkg_id))
                return CANCELLED
        else:
            log.warn("{} has no uninstaller; its installed files stay".format(pkg_id))
            result = FILES_LEFT
    macros.remove_package_macro(pkg_id)
    suitebar.remove_entry(pkg_id)
    shutil.rmtree(paths.package_dir(pkg_id), ignore_errors=True)
    reg = load_registry()
    reg.pop(pkg_id, None)
    save_registry(reg)
    log.info("Removed " + pkg_id)
    return result


def remove_retired(item):
    """Remove what is left of a tool that was taken off DIM Hub ("retired" in the catalog),
    without questions: its button, macro, icons, folder and DIM Hub's copy. Only DIM's own
    files: a third-party program the tool opened stays. Returns True if there was something.

    item: id, name and, for an installer-kind tool, install_dir (its folder in DIM_Tools)."""
    pkg_id, folder = str(item.get("id") or ""), str(item.get("install_dir") or "")
    if not re.match(r"^\w+$", pkg_id) or (folder and not re.match(r"^\w+$", folder)):
        return False   # the names become paths
    tool_dir = os.path.join(suitebar.suite_dir(), folder) if folder else ""
    installed = bool(tool_dir) and os.path.isdir(tool_dir)
    if not installed and pkg_id not in load_registry() and pkg_id not in suitebar.hub_entry_ids():
        return False
    if installed:
        files = [os.path.join(paths.user_macros_dir(), folder + end) for end in (".mcr", ".mcr.previous")]
        if host.IN_MAX:
            files += [os.path.join(host.max_dir("userIcons"), "{}_{}.bmp".format(folder, end))
                      for end in ("16i", "16a", "24i", "24a")]
        for path in files:
            try:
                if os.path.isfile(path):
                    os.remove(path)
            except OSError as exc:
                log.warn("Could not remove {}: {}".format(path, exc))
        shutil.rmtree(tool_dir, ignore_errors=True)
        if os.path.isfile(os.path.join(tool_dir, "toolbar_entry.json")):
            log.warn("Could not remove " + tool_dir)
            return False
    macros.remove_package_macro(pkg_id)
    suitebar.remove_entry(pkg_id)
    shutil.rmtree(paths.package_dir(pkg_id), ignore_errors=True)
    reg = load_registry()
    if reg.pop(pkg_id, None) is not None:
        save_registry(reg)
    log.info("Removed retired tool " + pkg_id)
    return True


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
