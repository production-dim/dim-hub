"""Upload dist/ to the rolling 'catalog' GitHub release (needs the gh CLI, logged in).

    python packaging/build.py
    python packaging/publish.py            # upload + remove stale assets
    python packaging/publish.py --dry-run  # show what would change

Everything lives in ONE release tagged 'catalog', so no release pile-up:
catalog.json, every package zip, icons, the runtime zip and the installer .mzp.
Assets no longer referenced by the new catalog are deleted.
"""

import json
import pathlib
import subprocess
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
DIST = PROJECT / "dist"
sys.path.insert(0, str(PROJECT / "runtime"))
from dimhub.version import CATALOG_TAG, GITHUB_REPO  # noqa: E402


def gh(*args, check=True):
    return subprocess.run(["gh"] + list(args), capture_output=True, text=True, check=check)


def main():
    dry = "--dry-run" in sys.argv
    files = [DIST / "catalog.json", DIST / "DIM_Hub_Installer.mzp", DIST / "DIM_Hub_Setup.exe"]
    files += sorted(DIST.glob("dimhub-runtime-*.zip"))
    files += sorted((DIST / "packages").glob("*.zip"))
    files += sorted((DIST / "icons").glob("*.png"))
    missing = [f for f in files if not f.is_file()]
    if missing or not (DIST / "catalog.json").is_file():
        raise SystemExit("Run packaging/build.py first.")
    wanted = {f.name for f in files}

    exists = gh("release", "view", CATALOG_TAG, "--repo", GITHUB_REPO, "--json", "assets", check=False)
    current = {a["name"] for a in json.loads(exists.stdout)["assets"]} if exists.returncode == 0 else set()
    stale = sorted(current - wanted)

    print("Repo {}  release '{}'".format(GITHUB_REPO, CATALOG_TAG))
    print("  upload {} files, delete {} stale: {}".format(len(files), len(stale), ", ".join(stale) or "-"))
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
