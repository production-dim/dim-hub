"""Upload dist/ to the rolling 'catalog' GitHub release (needs the gh CLI, logged in).

    python packaging/build.py
    python packaging/publish.py            # upload + remove stale assets
    python packaging/publish.py --dry-run  # show what would change

Everything lives in ONE release tagged 'catalog', so no release pile-up:
catalog.json, every package zip, icons, the runtime zip and the installer .mzp.
Older versions of each tool zip and runtime zip are kept (the newest KEEP_VERSIONS
per name), because a 3ds Max that checked before this publish still points at
them; anything else no longer referenced by the new catalog is deleted.
"""

import json
import re
import pathlib
import subprocess
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
DIST = PROJECT / "dist"
sys.path.insert(0, str(PROJECT / "runtime"))
from dimhub.version import CATALOG_TAG, GITHUB_REPO  # noqa: E402


KEEP_VERSIONS = 3
VERSIONED = re.compile(r"^(?P<family>.+)-(?P<version>\d+(?:\.\d+)*)\.zip$")


def _version_key(v):
    return tuple(int(x) for x in v.split("."))


def stale_assets(current, wanted):
    """Assets to delete: not in the new build, and not one of the newest
    KEEP_VERSIONS versions of a tool/runtime zip."""
    families = {}
    for name in current | wanted:
        m = VERSIONED.match(name)
        if m:
            families.setdefault(m.group("family"), []).append((_version_key(m.group("version")), name))
    keep = set(wanted)
    for items in families.values():
        keep.update(name for _v, name in sorted(items, reverse=True)[:KEEP_VERSIONS])
    return sorted(current - keep)


def gh(*args, check=True):
    return subprocess.run(["gh"] + list(args), capture_output=True, text=True, check=check)


def main():
    dry = "--dry-run" in sys.argv
    if not (DIST / "catalog.json").is_file():
        raise SystemExit("Run packaging/build.py first.")
    # Upload exactly what catalog.json lists (draft tools are built into dist/ for local
    # testing but are not in catalog.json, so they are never uploaded).
    cat = json.loads((DIST / "catalog.json").read_text(encoding="utf-8"))
    pkgs = cat.get("packages", []) + cat.get("installer_packages", [])
    files = [DIST / "catalog.json", DIST / "DIM_Hub_Installer.mzp", DIST / "DIM_Hub_Setup.exe"]
    files += sorted(DIST.glob("dimhub-runtime-*.zip"))
    files += sorted(DIST / "packages" / p["url"].rsplit("/", 1)[-1] for p in pkgs)
    files += sorted(DIST / "icons" / p["icon_url"].rsplit("/", 1)[-1] for p in pkgs if p.get("icon_url"))
    missing = [f for f in files if not f.is_file()]
    if missing:
        raise SystemExit("Missing in dist/ (run packaging/build.py first): " + ", ".join(f.name for f in missing))
    wanted = {f.name for f in files}

    exists = gh("release", "view", CATALOG_TAG, "--repo", GITHUB_REPO, "--json", "assets", check=False)
    current = {a["name"] for a in json.loads(exists.stdout)["assets"]} if exists.returncode == 0 else set()
    stale = stale_assets(current, wanted)

    print("Repo {}  release '{}'".format(GITHUB_REPO, CATALOG_TAG))
    print("  upload {} files, delete {} stale: {}".format(len(files), len(stale), ", ".join(stale) or "-"))
    for p in sorted(pkgs, key=lambda x: (x.get("order") is None, x.get("order") or 0, x["id"])):
        print("    {:>2}  {:<32} {:<9} {}".format("--" if p.get("order") is None else "{:02d}".format(p["order"]), p["id"], p.get("kind", "python"), p["version"]))
    drafts = sorted(set(f.name for f in (DIST / "packages").glob("*.zip")) - set(f.name for f in files))
    if drafts:
        print("  not uploaded (draft, local test only): " + ", ".join(drafts))
    if dry:
        return
    if exists.returncode != 0:
        gh("release", "create", CATALOG_TAG, "--repo", GITHUB_REPO, "--title", "DIM Hub catalog",
           "--notes", "Rolling release used by DIM Hub. Do not delete.", "--latest=false")
    gh("release", "upload", CATALOG_TAG, "--repo", GITHUB_REPO, "--clobber", *[str(f) for f in files])
    for name in stale:
        gh("release", "delete-asset", CATALOG_TAG, name, "--repo", GITHUB_REPO, "--yes")
    print("Published.")


if __name__ == "__main__":
    main()
