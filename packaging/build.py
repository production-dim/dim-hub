"""Build everything DIM Hub publishes into dist/.

    python packaging/build.py

Options
  --notes "text"   changelog line for tools whose files changed
  --no-exe         skip DIM_Hub_Setup.exe
  --dry-run        build everything but do not write tools.json, published.json or version.py

Outputs
  dist/packages/<id>-<version>.zip   one per tool (manifest.json, entry .py or Fuentes/, icon.png, docs)
  dist/icons/icon-<id>.png           catalog icons shown in Discover before install
  dist/dimhub-runtime-<ver>.zip      runtime self-update payload
  dist/DIM_Hub_Installer.mzp         drag-and-drop installer for 3ds Max
  dist/catalog.json                  GitHub release URLs (what gets published)
  dist/catalog.local.json            file:/// URLs to dist/ (test before publishing)

Tool sources are read from the dim_tools project. Two package kinds:
  python     <folder>/SourceCode/<entry>.py, run by DIM Hub (manifest schema 1)
  installer  <folder>/Fuentes/mzp.run + Instalar.ms (+ Desinstalar.ms); the whole Fuentes/
             folder is shipped and DIM Hub runs Instalar.ms inside 3ds Max (manifest schema 2)
Icon: <folder>/Logo.png, else Z_SCRIPTS_ICONS/<name>_BaseIcon.png. Docs: *_Manual_EN/ES.pdf,
LEEME.txt, "Guia interactiva.html". A single-file tool with no dim_tools folder falls back to
the installed usermacros copy.

tools.json fields per tool: id, name, source (dim_tools folder), version, category,
description, changelog, and optional order (NN, toolbar order), entry (python kind, when
SourceCode holds several .py), min_max_version, draft (true = built for local testing
only: left out of catalog.json and never uploaded).
If a tool's source folder is missing but exactly one folder starts with its NN ("07_..."),
the build uses that folder and updates source (so renaming 01-09 needs no manual edit).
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


IGNORED_FOLDERS = {"Z_SCRIPTS_ICONS"}
NN_FOLDER = re.compile(r"^(\d{2})_(.+)$")


def tool_folder(src):
    folder = DIM_TOOLS / src
    return folder if folder.is_dir() else None


def tool_kind(folder):
    if folder is not None and (folder / "Fuentes" / "mzp.run").is_file():
        return "installer"
    return "python"


def find_entry(src, folder, entry=None):
    """The single-file tool's .py: tools.json 'entry', else SourceCode/<src>.py, else the
    only .py in SourceCode/, else the usermacros copy (tools that only live there)."""
    if folder is not None:
        code = folder / "SourceCode"
        if entry:
            return first_existing(code / entry)
        if (code / (src + ".py")).is_file():
            return code / (src + ".py")
        found = sorted(code.glob("*.py")) if code.is_dir() else []
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            raise SystemExit("{}: several .py files in SourceCode; set 'entry' in tools.json".format(src))
    return first_existing(USERMACROS / ((entry or src + ".py")))


def find_docs(src, folder, stems):
    """Manuals: {'en': pdf, 'es': pdf, 'readme': LEEME.txt, 'guide': html}."""
    docs = {}
    for lang in ("EN", "ES"):
        cands = []
        for stem in stems:
            name = "{}_Manual_{}.pdf".format(stem, lang)
            cands += [folder / name if folder else None, USERMACROS / name]
        if folder is not None:
            cands += sorted(folder.glob("*_Manual_{}.pdf".format(lang)))
        m = first_existing(*cands)
        if m:
            docs[lang.lower()] = m
    if folder is not None:
        for key, name in (("readme", "LEEME.txt"), ("guide", "Guia interactiva.html")):
            if (folder / name).is_file():
                docs[key] = folder / name
    return docs


def find_icon(folder, stems):
    cands = [folder / "Logo.png" if folder else None]
    cands += [DIM_TOOLS / "Z_SCRIPTS_ICONS" / (stem + "_BaseIcon.png") for stem in stems]
    cands += [USERICONS / (stem + "_32a.bmp") for stem in stems]
    return first_existing(*cands)


def fuentes_files(folder):
    root = folder / "Fuentes"
    return sorted(f for f in root.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc")


def find_sources(tool):
    """Everything a tool is built from. Returns a dict, or None when nothing is found."""
    src = tool["source"]
    folder = tool_folder(src)
    kind = tool_kind(folder)
    if kind == "installer":
        stems = [src]
        files = fuentes_files(folder)
        main = folder / "Fuentes" / "Instalar.ms"
        if not main.is_file():
            raise SystemExit("{}: Fuentes/Instalar.ms is missing".format(src))
    else:
        py = find_entry(src, folder, tool.get("entry"))
        if not py:
            return None
        stems = [src, py.stem]
        files = [py]
    docs = find_docs(src, folder, stems)
    icon = find_icon(folder, stems)
    return {"kind": kind, "folder": folder, "files": files, "docs": docs, "icon": icon}


def installer_info(folder):
    """What a Fuentes/ installer will put on the toolbar, and its install folder name."""
    fu = folder / "Fuentes"
    info = {"toolbar": None, "install_dir": ""}
    tb = fu / "toolbar_entry.json"
    if tb.is_file():
        data = json.loads(tb.read_text(encoding="utf-8-sig"))
        info["bar"] = data.get("bar", "")   # its category toolbar
        info["toolbar"] = {k: data[k] for k in ("macro", "category", "label", "order", "always_on") if k in data}
    text = (fu / "Instalar.ms").read_text(encoding="utf-8-sig", errors="replace")
    m = re.search(r'local\s+TOOL_ID\s*=\s*"([^"]+)"', text)
    if m:
        info["install_dir"] = m.group(1)
    return info


def folder_order(name):
    m = NN_FOLDER.match(name)
    return int(m.group(1)) if m else None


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
    found = find_sources(tool)
    if not found:
        raise SystemExit("No source found for {} ({})".format(tid, src))
    kind, folder = found["kind"], found["folder"]

    stage = workdir / tid
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    manifest_docs = {}
    for key, path in found["docs"].items():
        shutil.copyfile(path, stage / path.name)
        manifest_docs[key] = path.name
    has_icon = make_icon(found["icon"], stage / "icon.png")
    order = tool.get("order", folder_order(folder.name) if folder else None)

    if kind == "installer":
        for f in found["files"]:
            dest = stage / f.relative_to(folder)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
        info = installer_info(folder)
        if info.get("bar") and info["bar"] != tool["category"]:
            raise SystemExit("{}: category is {} in tools.json but its toolbar_entry.json says {}".format(tid, tool["category"], info["bar"]))
        manifest = {
            "schema": 2,
            "kind": "installer",
            "id": tid,
            "name": tool["name"],
            "version": tool["version"],
            "author": tool.get("author", author),
            "category": tool["category"],
            "description": tool["description"],
            "installer": "Fuentes/Instalar.ms",
            "uninstaller": "Fuentes/Desinstalar.ms" if (folder / "Fuentes" / "Desinstalar.ms").is_file() else "",
            "install_dir": info["install_dir"],
            "toolbar": info["toolbar"],
            "order": order,
            "icon": "icon.png" if has_icon else "",
            "manuals": manifest_docs,
            "changelog": tool.get("changelog", []),
            "min_max_version": tool.get("min_max_version", 2025),
        }
    else:
        # Exactly the schema-1 manifest of runtime 1.0.x, so unchanged tools keep the
        # same zip bytes (and sha256). 'kind' and 'order' travel in the catalog instead.
        py = found["files"][0]
        shutil.copyfile(py, stage / py.name)
        manifest = {
            "schema": 1,
            "id": tid,
            "name": tool["name"],
            "version": tool["version"],
            "author": tool.get("author", author),
            "category": tool["category"],
            "description": tool["description"],
            "entry": py.name,
            "icon": "icon.png" if has_icon else "",
            "manuals": manifest_docs,
            "changelog": tool.get("changelog", []),
            "min_max_version": tool.get("min_max_version", 2022),
        }
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    zip_name = "{}-{}.zip".format(tid, tool["version"])
    zip_path = DIST / "packages" / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(p for p in stage.rglob("*") if p.is_file()):
            zip_add(zf, f, f.relative_to(stage).as_posix())

    icon_name = None
    if has_icon:
        icon_name = "icon-{}.png".format(tid)
        shutil.copyfile(stage / "icon.png", DIST / "icons" / icon_name)

    where = "Fuentes ({} files)".format(len(found["files"])) if kind == "installer" else (
        "dim_tools" if "SourceCode" in str(found["files"][0]) else "usermacros")
    print("  {:>2} {:<32} {:<9} {:<8} {:>6} KB  {}{}  src={}  docs={}  icon={}".format(
        "--" if order is None else "{:02d}".format(order), tid, kind, tool["version"], zip_path.stat().st_size // 1024,
        "DRAFT " if tool.get("draft") else "", src, where,
        ",".join(sorted(manifest_docs)) or "-", "yes" if has_icon else "monogram"))
    if kind == "installer":
        if not manifest["uninstaller"]:
            print("     note: no Fuentes/Desinstalar.ms, so DIM Hub cannot remove its files")
        if not manifest["toolbar"]:
            print("     note: no Fuentes/toolbar_entry.json, so its button is not on the DIM Tools toolbar")
    else:
        non_ascii = check_ascii(stage / manifest["entry"])
        if non_ascii:
            print("     note: {} non-ASCII character(s) in source (fine: DIM Hub reads it as UTF-8)".format(len(non_ascii)))

    entry_meta = {k: manifest[k] for k in ("id", "name", "version", "author", "category", "description", "changelog", "min_max_version")}
    entry_meta.update({"kind": kind, "order": order})
    entry_meta.update({"asset": zip_name, "icon_asset": icon_name, "sha256": sha256(zip_path), "size": zip_path.stat().st_size,
                       "draft": bool(tool.get("draft"))})
    if tool.get("required"):
        entry_meta["required"] = True  # DIM Hub installs it by itself on every workstation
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


def write_catalogs(packages, runtime, retired=()):
    """catalog.json (GitHub URLs, drafts left out) and catalog.local.json (file:/// URLs to
    dist/, drafts included). Installer-kind tools go in 'installer_packages', which runtimes
    before 1.1 do not read: they never offer a tool they cannot install."""
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    for name, base in (("catalog.json", RELEASE_BASE), ("catalog.local.json", DIST.as_uri() + "/")):
        local = name == "catalog.local.json"
        sub = (lambda folder: folder + "/") if local else (lambda folder: "")
        lists = {"packages": [], "installer_packages": []}
        for p in packages:
            if p["draft"] and not local:
                continue
            item = {k: v for k, v in p.items() if k not in ("asset", "icon_asset", "draft")}
            item["url"] = base + sub("packages") + p["asset"]
            item["icon_url"] = (base + sub("icons") + p["icon_asset"]) if p["icon_asset"] else None
            lists["installer_packages" if p["kind"] == "installer" else "packages"].append(item)
        cat = {
            "schema": 1,
            "updated": now,
            "runtime": {"version": runtime["version"], "url": base + runtime["asset"], "sha256": runtime["sha256"]},
        }
        cat.update(lists)
        cat["retired"] = list(retired)   # removed from the workstations by runtime 1.2.1+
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
    found = find_sources(tool)
    if not found:
        return None
    if found["kind"] == "python":   # same recipe as before: published fingerprints stay valid
        return fingerprint([found["files"][0], found["icon"]] + list(found["docs"].values()))
    h = hashlib.sha256()
    root = found["folder"]
    for p in sorted(found["files"] + [found["icon"]] + list(found["docs"].values()), key=lambda x: str(x) if x else ""):
        if p:
            h.update(p.relative_to(root).as_posix().encode() if root in p.parents else p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()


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
    """Name + one-line description for a folder not yet in tools.json."""
    m = NN_FOLDER.match(folder.name)
    if (folder / "Fuentes" / "mzp.run").is_file():
        info = installer_info(folder)
        name = (info["toolbar"] or {}).get("label") or (m.group(2) if m else folder.name).replace("_", " ")
        desc = ""
        readme = folder / "LEEME.txt"
        if readme.is_file():
            lines = [l.strip() for l in readme.read_text(encoding="utf-8-sig", errors="replace").splitlines()]
            body = [l for l in lines[1:] if l and not l.isupper() and len(l) > 20]
            desc = body[0] if body else ""
        return name, desc[:160]
    py = find_entry(folder.name, folder)
    src = py.read_text(encoding="utf-8", errors="replace") if py else ""
    doc = re.search(r'"""(.*?)"""', src, re.S)
    lines = [l.strip() for l in (doc.group(1) if doc else "").splitlines()]
    lines = [l for l in lines if l and not set(l) <= set("-=")]
    name = re.split(r"\s+[\-|(]", lines[0])[0].strip() if lines else (m.group(2) if m else folder.name).replace("_", " ")
    desc = ""
    for l in lines[1:]:
        if l.lower().startswith(("dim tools suite", "run:", "(formerly")):
            continue
        desc = l
        break
    return name or folder.name, desc[:160]


def is_tool_folder(folder):
    if not folder.is_dir() or folder.name in IGNORED_FOLDERS or folder.name.startswith(("_", ".")):
        return False
    if (folder / "Fuentes" / "mzp.run").is_file():
        return True
    code = folder / "SourceCode"
    return code.is_dir() and any(code.glob("*.py"))


def new_tool_id(folder_name):
    m = NN_FOLDER.match(folder_name)
    return camel_to_snake(m.group(2) if m else folder_name)


def follow_renames(cfg):
    """A tool whose source folder is gone but whose NN matches exactly one folder
    ("07_DIM_Mapping_Tool") is pointed at that folder. Returns True if tools.json changed."""
    changed = False
    folders = [f for f in DIM_TOOLS.iterdir() if is_tool_folder(f)]
    for tool in cfg["tools"]:
        if tool_folder(tool["source"]) is not None or tool.get("order") is None:
            continue
        hits = [f for f in folders if folder_order(f.name) == tool["order"]]
        if len(hits) == 1:
            print("  > {}: source {} -> {}".format(tool["id"], tool["source"], hits[0].name))
            tool["source"] = hits[0].name
            changed = True
    return changed


def detect_changes(cfg, notes, dry_run=False):
    """Auto-bump tools whose files changed, add new dim_tools folders, bump the runtime.
    dry_run: same decisions, but nothing is written to disk."""
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else {}
    today = datetime.date.today().isoformat()
    changed_cfg = follow_renames(cfg)

    # New tools: a dim_tools folder with SourceCode/*.py or Fuentes/mzp.run not listed yet.
    listed = {t["source"] for t in cfg["tools"]} | set(cfg.get("local_only", []))
    for folder in sorted(p for p in DIM_TOOLS.iterdir() if is_tool_folder(p)):
        if folder.name in listed:
            continue
        name, desc = describe_new_tool(folder)
        tid = new_tool_id(folder.name)
        tool = {
            "id": tid, "name": name, "source": folder.name, "version": "1.0.0", "category": "Other",
            "description": desc or "New DIM tool.",
            "changelog": [{"version": "1.0.0", "date": today, "notes": [notes or "First release on DIM Hub."]}],
        }
        if folder_order(folder.name) is not None:
            tool["order"] = folder_order(folder.name)
        cfg["tools"].append(tool)
        changed_cfg = True
        print("  + new tool found: {} ({}) - set its category (Utilities, Modeling, Camera or Materials) and description in tools.json".format(name, tid))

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
        if not dry_run:
            VERSION_FILE.write_text(text.replace('RUNTIME_VERSION = "{}"'.format(current), 'RUNTIME_VERSION = "{}"'.format(new)), encoding="utf-8")
        print("  ^ DIM Hub runtime changed -> v{}".format(new))
        current = new
    state["__runtime__"] = {"version": current, "fingerprint": fp}

    if dry_run:
        print("  (dry run: tools.json, published.json and version.py left unchanged)")
        return current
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
    runtime_version = detect_changes(cfg, notes, dry_run="--dry-run" in sys.argv)
    global RUNTIME_VERSION
    RUNTIME_VERSION = runtime_version
    ids = [t["id"] for t in cfg["tools"]]
    if len(ids) != len(set(ids)) or any(not re.match(r"^[a-z0-9_]+$", i) for i in ids):
        raise SystemExit("Tool ids must be unique lowercase snake_case.")
    shutil.rmtree(DIST, ignore_errors=True)
    for sub in ("packages", "icons"):
        (DIST / sub).mkdir(parents=True)
    work = DIST / "_stage"
    print("Building {} tools from {}  (NN id kind version size)".format(len(ids), DIM_TOOLS))
    packages = [build_tool(t, cfg.get("author", "DIM Studio"), work) for t in cfg["tools"]]
    shutil.rmtree(work, ignore_errors=True)
    runtime = build_runtime()
    if "--no-exe" not in sys.argv:
        build_exe()
    write_catalogs(packages, runtime, cfg.get("retired", []))
    print("Done -> {}".format(DIST))


if __name__ == "__main__":
    main()
