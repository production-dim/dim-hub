"""Remote catalog (catalog.json on the GitHub release) + offline cache.

catalog.json schema 1:
{
  "schema": 1,
  "updated": "2026-12-17T12:00:00Z",
  "runtime":  {"version": "1.0.0", "url": "...zip", "sha256": "...", "notes": "..."},
  "packages": [
    {"id": "viewport_capture", "name": "Viewport Capture", "version": "1.0.0",
     "author": "DIM Studio", "category": "Viewport", "description": "...",
     "url": "...zip", "sha256": "...", "size": 12345, "icon_url": "...png",
     "changelog": [{"version": "1.0.0", "date": "2026-12-17", "notes": ["..."]}]}
  ]
}
Runtime 1.1+ also reads "installer_packages" (same fields plus "kind": "installer"),
kept apart so runtime 1.0.x never offers a tool it cannot install.
URLs may also be local paths or file:/// URLs (used for testing before publishing).
"""

import hashlib
import json
import os
import shutil
import urllib.parse
import urllib.request

from . import log, paths

USER_AGENT = "DIM-Hub-Runtime"
TIMEOUT = 20


def version_tuple(text):
    parts = []
    for chunk in str(text or "0").split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(candidate, current):
    return version_tuple(candidate) > version_tuple(current)


def _local_path(url):
    if url.startswith("file:"):
        return urllib.request.url2pathname(urllib.parse.urlparse(url).path)
    if os.path.isabs(url) or url[1:3] == ":\\" or url[1:3] == ":/":
        return url
    return None


def download(url, dest, progress=None):
    """Copy/download url to dest. progress(done_bytes, total_bytes)."""
    local = _local_path(url)
    tmp = dest + ".part"
    if local:
        shutil.copyfile(local, tmp)
    else:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp, open(tmp, "wb") as fh:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    os.replace(tmp, dest)
    return dest


def read_text(url):
    local = _local_path(url)
    if local:
        with open(local, "r", encoding="utf-8") as fh:
            return fh.read()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _cache_file():
    return os.path.join(paths.data_dir(), "catalog_cache.json")


def fetch(url):
    """Return (catalog_dict, online_bool). Falls back to the last cached copy."""
    try:
        data = json.loads(read_text(url))
        if not isinstance(data.get("packages"), list):
            raise ValueError("catalog has no package list")
        with open(_cache_file(), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        _cache_icons(data)
        log.info("Catalog loaded: {} packages from {}".format(len(data["packages"]) + len(data.get("installer_packages") or []), url))
        return data, True
    except Exception:
        log.error("Catalog fetch failed for " + url)
        return load_cached(), False


def load_cached():
    try:
        with open(_cache_file(), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"schema": 1, "packages": []}


def icon_cache_path(pkg):
    return os.path.join(paths.cache_dir("icons"), "{}-{}.png".format(pkg["id"], pkg.get("version", "0")))


def _cache_icons(data):
    for pkg in data.get("packages", []) + (data.get("installer_packages") or []):
        url = pkg.get("icon_url")
        if not url:
            continue
        dest = icon_cache_path(pkg)
        if os.path.isfile(dest):
            continue
        try:
            download(url, dest)
        except Exception:
            log.warn("Icon download failed for " + pkg.get("id", "?"))
