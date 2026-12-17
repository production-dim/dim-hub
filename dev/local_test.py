"""Local test mode: point a real 3ds Max install of DIM Hub at this repo's build
instead of GitHub. Nothing is published.

    python packaging/build.py --no-exe --dry-run    # fills dist/ (drafts included in catalog.local.json)
    python dev/local_test.py on                     # 3ds Max closed
    ... test in 3ds Max ...
    python dev/local_test.py off                    # put everything back
    python dev/local_test.py status

"on" backs up <userScripts>/DIM_Hub/runtime, copies runtime/dimhub from this repo in
its place, and sets the catalog URL to dist/catalog.local.json. "off" restores the
runtime and the catalog URL. Tools installed while testing stay installed: remove
them from the Manager before "off" if they should go.

Options: --max 2025 (default: every 3ds Max user folder that has DIM Hub).
"""

import glob
import json
import os
import pathlib
import shutil
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
DIST_CATALOG = PROJECT / "dist" / "catalog.local.json"
STATE = "localtest.json"
BACKUP = "runtime.localtest-backup"


def hub_roots(year=None):
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Autodesk", "3dsMax")
    pattern = "{} - 64bit".format(year) if year else "* - 64bit"
    return [pathlib.Path(p) for p in sorted(glob.glob(os.path.join(base, pattern, "*", "scripts", "DIM_Hub")))
            if os.path.isdir(os.path.join(p, "runtime"))]


def _settings(root):
    path = root / "data" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return path, data


def _save_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def turn_on(root):
    if not DIST_CATALOG.is_file():
        raise SystemExit("Build first: python packaging/build.py --no-exe --dry-run")
    state_file = root / "data" / STATE
    path, settings = _settings(root)
    updates = settings.setdefault("Updates", {})
    if not state_file.is_file():
        shutil.rmtree(root / BACKUP, ignore_errors=True)
        shutil.copytree(root / "runtime", root / BACKUP)
        _save_json(state_file, {"catalog_url": updates.get("CatalogUrl", "")})
    shutil.rmtree(root / "runtime", ignore_errors=True)
    shutil.copytree(PROJECT / "runtime" / "dimhub", root / "runtime" / "dimhub",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    updates["CatalogUrl"] = DIST_CATALOG.as_uri()
    updates["LastCheckUtc"] = ""  # check at the next start
    _save_json(path, settings)
    print("ON   {}\n     runtime from repo, catalog {}".format(root, DIST_CATALOG))


def turn_off(root):
    state_file = root / "data" / STATE
    if not state_file.is_file():
        print("off  {} (local test mode was not on)".format(root))
        return
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if (root / BACKUP).is_dir():
        shutil.rmtree(root / "runtime", ignore_errors=True)
        os.replace(root / BACKUP, root / "runtime")
    path, settings = _settings(root)
    updates = settings.setdefault("Updates", {})
    if state.get("catalog_url"):
        updates["CatalogUrl"] = state["catalog_url"]
    else:
        updates.pop("CatalogUrl", None)
    updates["LastCheckUtc"] = ""
    _save_json(path, settings)
    os.remove(state_file)
    print("OFF  {}\n     runtime and catalog URL restored".format(root))


def status(root):
    on = (root / "data" / STATE).is_file()
    _, settings = _settings(root)
    print("{}  {}\n     catalog {}".format("ON " if on else "off", root, settings.get("Updates", {}).get("CatalogUrl", "(default)")))


def main():
    args = sys.argv[1:]
    year = None
    if "--max" in args:
        year = args[args.index("--max") + 1]
    cmd = args[0] if args else "status"
    roots = hub_roots(year)
    if not roots:
        raise SystemExit("No DIM Hub install found for 3ds Max {}".format(year or "(any)"))
    for root in roots:
        {"on": turn_on, "off": turn_off, "status": status}[cmd](root)


if __name__ == "__main__":
    main()
