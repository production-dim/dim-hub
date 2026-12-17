"""Build everything DIM Hub publishes into dist/.

    python packaging/build.py

Outputs
  dist/packages/<id>-<version>.zip   one per tool (manifest.json, entry .py, icon.png, manuals)
  dist/icons/icon-<id>.png           catalog icons shown in Discover before install
  dist/dimhub-runtime-<ver>.zip      runtime self-update payload
  dist/DIM_Hub_Installer.mzp         drag-and-drop installer for 3ds Max
  dist/catalog.json                  GitHub release URLs (what gets published)
  dist/catalog.local.json            file:/// URLs to dist/ (test before publishing)

Tool sources are read from the dim_tools project (SourceCode/<Tool>.py, manuals,
Z_SCRIPTS_ICONS) with the installed usermacros copy as fallback.
"""

import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parent
DIST = PROJECT / "dist"
RUNTIME_SRC = PROJECT / "runtime"
INSTALLER_SRC = PROJECT / "installer"

DIM_TOOLS = pathlib.Path(os.environ.get("DIM_TOOLS_DIR", PROJECT.parent / "dim_tools"))
MAX_USER = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Autodesk" / "3dsMax" / "2025 - 64bit" / "ENU"
USERMACROS = pathlib.Path(os.environ.get("MAX_USERMACROS_DIR", MAX_USER / "usermacros"))
USERICONS = MAX_USER / "usericons"

sys.path.insert(0, str(RUNTIME_SRC))
from dimhub.version import CATALOG_TAG, GITHUB_REPO, RUNTIME_VERSION  # noqa: E402

RELEASE_BASE = "https://github.com/{}/releases/download/{}/".format(GITHUB_REPO, CATALOG_TAG)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def first_existing(*candidates):
    for c in candidates:
        if c and pathlib.Path(c).is_file():
            return pathlib.Path(c)
    return None


def find_sources(src):
    py = first_existing(DIM_TOOLS / src / "SourceCode" / (src + ".py"), USERMACROS / (src + ".py"))
    manuals = {}
    for lang in ("EN", "ES"):
        name = "{}_Manual_{}.pdf".format(src, lang)
        m = first_existing(DIM_TOOLS / src / name, USERMACROS / name)
        if m:
            manuals[lang.lower()] = m
    icon = first_existing(DIM_TOOLS / "Z_SCRIPTS_ICONS" / (src + "_BaseIcon.png"), USERICONS / (src + "_32a.bmp"))
    return py, manuals, icon


def make_icon(src_icon, dest, size=128):
    """Square PNG, high-quality downscale. Returns False if no source icon."""
    if not src_icon:
        return False
    from PySide6 import QtCore, QtGui
    img = QtGui.QImage(str(src_icon))
    if img.isNull():
        return False
    img = img.scaled(size, size, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
    return img.save(str(dest), "PNG")


def check_ascii(py_path):
    text = py_path.read_text(encoding="utf-8")
    bad = sorted(set(c for c in text if ord(c) > 127))
    return bad


def build_tool(tool, author, workdir):
    tid, src = tool["id"], tool["source"]
    py, manuals, icon = find_sources(src)
    if not py:
        raise SystemExit("No source found for {} ({})".format(tid, src))

    stage = workdir / tid
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    entry = src + ".py"
    shutil.copyfile(py, stage / entry)
    manifest_manuals = {}
    for lang, path in manuals.items():
        shutil.copyfile(path, stage / path.name)
        manifest_manuals[lang] = path.name
    has_icon = make_icon(icon, stage / "icon.png")

    manifest = {
        "schema": 1,
        "id": tid,
        "name": tool["name"],
        "version": tool["version"],
        "author": tool.get("author", author),
        "category": tool["category"],
        "description": tool["description"],
        "entry": entry,
        "icon": "icon.png" if has_icon else "",
        "manuals": manifest_manuals,
        "changelog": tool.get("changelog", []),
        "min_max_version": 2022,
    }
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    zip_name = "{}-{}.zip".format(tid, tool["version"])
    zip_path = DIST / "packages" / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(stage.iterdir()):
            zip_add(zf, f, f.name)

    icon_name = None
    if has_icon:
        icon_name = "icon-{}.png".format(tid)
        shutil.copyfile(stage / "icon.png", DIST / "icons" / icon_name)

    print("  {:<24} {:<8} {:>8} KB  src={}  manuals={}  icon={}".format(
        tid, tool["version"], zip_path.stat().st_size // 1024,
        "dim_tools" if "SourceCode" in str(py) else "usermacros",
        ",".join(sorted(manifest_manuals)) or "-", "yes" if has_icon else "monogram"))
    non_ascii = check_ascii(stage / entry)
    if non_ascii:
        print("    note: {} non-ASCII character(s) in source (fine: DIM Hub reads it as UTF-8)".format(len(non_ascii)))

    entry_meta = {k: manifest[k] for k in ("id", "name", "version", "author", "category", "description", "changelog")}
    entry_meta.update({"asset": zip_name, "icon_asset": icon_name, "sha256": sha256(zip_path), "size": zip_path.stat().st_size})
    return entry_meta



FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)


def zip_add(zf, path, arcname):
    """Add a file with a fixed timestamp and permissions, so an unchanged tool
    always zips to identical bytes (same sha256). Otherwise every publish changes
    every checksum and clients holding the previous catalog fail to install."""
    info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, pathlib.Path(path).read_bytes())


def build_runtime():
    zip_path = DIST / "dimhub-runtime-{}.zip".format(RUNTIME_VERSION)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted((RUNTIME_SRC / "dimhub").rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                zip_add(zf, f, f.relative_to(RUNTIME_SRC).as_posix())
    mzp = DIST / "DIM_Hub_Installer.mzp"
    with zipfile.ZipFile(mzp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in ("mzp.run", "install.ms", "install_hub.py", "dimhub_startup.ms"):
            zip_add(zf, INSTALLER_SRC / name, name)
        for f in sorted((RUNTIME_SRC / "dimhub").rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                zip_add(zf, f, "runtime/" + f.relative_to(RUNTIME_SRC).as_posix())
    print("  runtime {}  -> {} ({} KB), {} ({} KB)".format(
        RUNTIME_VERSION, zip_path.name, zip_path.stat().st_size // 1024, mzp.name, mzp.stat().st_size // 1024))
    return {"version": RUNTIME_VERSION, "asset": zip_path.name, "sha256": sha256(zip_path)}


def build_exe():
    """DIM_Hub_Setup.exe: Tk setup window + embedded runtime (PyInstaller one-file)."""
    import subprocess
    work = DIST / "_pyi"
    payload = work / "payload"
    shutil.rmtree(work, ignore_errors=True)
    payload.mkdir(parents=True)
    shutil.copytree(RUNTIME_SRC / "dimhub", payload / "runtime" / "dimhub", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(INSTALLER_SRC / "dimhub_startup.ms", payload / "dimhub_startup.ms")

    # App icon from the same logo the Manager draws.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])  # noqa: F841
    from dimhub.ui import icons, theme
    ico = payload / "dimhub.ico"
    icons.logo_pixmap(theme.get(theme.DEFAULT), 128).toImage().save(str(ico), "ICO")

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "DIM_Hub_Setup", "--icon", str(ico),
           "--add-data", "{};payload".format(payload),
           "--distpath", str(DIST), "--workpath", str(work / "build"), "--specpath", str(work),
           str(INSTALLER_SRC / "setup_app.py")]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr[-3000:])
        raise SystemExit("PyInstaller failed.")
    shutil.rmtree(work, ignore_errors=True)
    exe = DIST / "DIM_Hub_Setup.exe"
    print("  setup   -> {} ({} MB)".format(exe.name, round(exe.stat().st_size / 1048576.0, 1)))


def write_catalogs(packages, runtime):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    for name, base in (("catalog.json", RELEASE_BASE), ("catalog.local.json", DIST.as_uri() + "/")):
        sub = (lambda folder: folder + "/") if name == "catalog.local.json" else (lambda folder: "")
        pk = []
        for p in packages:
            item = {k: v for k, v in p.items() if k not in ("asset", "icon_asset")}
            item["url"] = base + sub("packages") + p["asset"]
            item["icon_url"] = (base + sub("icons") + p["icon_asset"]) if p["icon_asset"] else None
            pk.append(item)
        cat = {
            "schema": 1,
            "updated": now,
            "runtime": {"version": runtime["version"], "url": base + runtime["asset"], "sha256": runtime["sha256"]},
            "packages": pk,
        }
        (DIST / name).write_text(json.dumps(cat, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- change detection
STATE_FILE = HERE / "published.json"   # what each id/version was built from
VERSION_FILE = RUNTIME_SRC / "dimhub" / "version.py"


def fingerprint(paths_):
    h = hashlib.sha256()
    for p in sorted(str(x) for x in paths_ if x):
        h.update(pathlib.Path(p).name.encode())
        h.update(pathlib.Path(p).read_bytes())
    return h.hexdigest()


def tool_fingerprint(tool):
    py, manuals, icon = find_sources(tool["source"])
    return fingerprint([py, icon] + list(manuals.values())) if py else None


def runtime_fingerprint():
    files = [f for f in sorted((RUNTIME_SRC / "dimhub").rglob("*.py")) if "__pycache__" not in f.parts and f != VERSION_FILE]
    # setup_app.py only affects the .exe, not what runs inside 3ds Max: no runtime bump for it.
    files += sorted(f for f in INSTALLER_SRC.iterdir() if f.name != "setup_app.py")
    return fingerprint(files)


def bump(version):
    parts = [int(x) for x in version.split(".")] + [0, 0]
    return "{}.{}.{}".format(parts[0], parts[1], parts[2] + 1)


def camel_to_snake(name):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.replace("-", "_").replace(" ", "_"))
    return re.sub(r"_+", "_", s).lower().strip("_")


def describe_new_tool(folder):
    """Name + one-line description from the tool's docstring."""
    src = (folder / "SourceCode" / (folder.name + ".py")).read_text(encoding="utf-8", errors="replace")
    m = re.search(r'"""(.*?)"""', src, re.S)
    lines = [l.strip() for l in (m.group(1) if m else "").splitlines()]
    lines = [l for l in lines if l and not set(l) <= set("-=")]
    name = re.split(r"\s+[\-|(]", lines[0])[0].strip() if lines else folder.name.replace("_", " ")
    desc = ""
    for l in lines[1:]:
        if l.lower().startswith(("dim tools suite", "run:", "(formerly")):
            continue
        desc = l
        break
    return name or folder.name, desc[:160]


def detect_changes(cfg, notes):
    """Auto-bump tools whose files changed, add new dim_tools folders, bump the runtime."""
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else {}
    today = datetime.date.today().isoformat()
    changed_cfg = False

    # New tools: any dim_tools/<X>/SourceCode/<X>.py not listed yet.
    listed = {t["source"] for t in cfg["tools"]} | set(cfg.get("local_only", []))
    for folder in sorted(p for p in DIM_TOOLS.iterdir() if p.is_dir()):
        if folder.name in listed or not (folder / "SourceCode" / (folder.name + ".py")).is_file():
            continue
        name, desc = describe_new_tool(folder)
        tid = camel_to_snake(folder.name)
        cfg["tools"].append({
            "id": tid, "name": name, "source": folder.name, "version": "1.0.0", "category": "Other",
            "description": desc or "New DIM tool.",
            "changelog": [{"version": "1.0.0", "date": today, "notes": [notes or "First release on DIM Hub."]}],
        })
        changed_cfg = True
        print("  + new tool found: {} ({}) - set its category (Organization, Modeling, Capture or Render) and description in tools.json".format(name, tid))

    # Changed tools: same version as last build but different files -> patch bump.
    for tool in cfg["tools"]:
        fp = tool_fingerprint(tool)
        prev = state.get(tool["id"])
        if prev and fp and prev["fingerprint"] != fp and prev["version"] == tool["version"]:
            tool["version"] = bump(tool["version"])
            tool.setdefault("changelog", []).insert(0, {"version": tool["version"], "date": today, "notes": [notes or "Updated."]})
            changed_cfg = True
            print("  ^ {} changed -> v{}".format(tool["id"], tool["version"]))
        state[tool["id"]] = {"version": tool["version"], "fingerprint": fp}

    # Runtime: bump version.py when its code changed.
    text = VERSION_FILE.read_text(encoding="utf-8")
    current = re.search(r'RUNTIME_VERSION = "([^"]+)"', text).group(1)
    fp = runtime_fingerprint()
    prev = state.get("__runtime__")
    if prev and prev["fingerprint"] != fp and prev["version"] == current:
        new = bump(current)
        VERSION_FILE.write_text(text.replace('RUNTIME_VERSION = "{}"'.format(current), 'RUNTIME_VERSION = "{}"'.format(new)), encoding="utf-8")
        print("  ^ DIM Hub runtime changed -> v{}".format(new))
        current = new
    state["__runtime__"] = {"version": current, "fingerprint": fp}

    if changed_cfg:
        (HERE / "tools.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return current


def main():
    notes = ""
    if "--notes" in sys.argv:
        notes = sys.argv[sys.argv.index("--notes") + 1]
    cfg = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
    print("Checking for changes in {}".format(DIM_TOOLS))
    runtime_version = detect_changes(cfg, notes)
    global RUNTIME_VERSION
    RUNTIME_VERSION = runtime_version
    ids = [t["id"] for t in cfg["tools"]]
    if len(ids) != len(set(ids)) or any(not re.match(r"^[a-z0-9_]+$", i) for i in ids):
        raise SystemExit("Tool ids must be unique lowercase snake_case.")
    shutil.rmtree(DIST, ignore_errors=True)
    for sub in ("packages", "icons"):
        (DIST / sub).mkdir(parents=True)
    work = DIST / "_stage"
    print("Building {} tools from {}".format(len(ids), DIM_TOOLS))
    packages = [build_tool(t, cfg.get("author", "DIM Studio"), work) for t in cfg["tools"]]
    shutil.rmtree(work, ignore_errors=True)
    runtime = build_runtime()
    if "--no-exe" not in sys.argv:
        build_exe()
    write_catalogs(packages, runtime)
    print("Done -> {}".format(DIST))


if __name__ == "__main__":
    main()
