"""The Hub service: one object that the Manager, toolbar and startup share.

Holds settings, the installed registry and the catalog; runs network work in a
thread pool and always delivers results back on the Qt main thread.
"""

import datetime
import os
import subprocess
import sys
import threading
import time

from . import catalog, categories, host, installer, log, paths, suitebar
from .qt import QtCore, Signal
from .settings import Settings
from .version import RUNTIME_VERSION


# ---------------------------------------------------------------- async helper
# 3ds Max keeps Python's GIL while its UI is idle, so a plain worker thread (or a
# QThreadPool job) gets no time to run and a download never finishes. Instead a
# daemon thread does the work and a main-thread QTimer polls for the result; each
# tick sleeps a few ms, which releases the GIL and lets the worker progress.
POLL_MS = 40
YIELD_S = 0.008
_JOBS = []
_POLL_TIMER = None


class _Job(object):
    def __init__(self, fn, callback):
        self.fn = fn
        self.callback = callback
        self.done = False
        self.started = time.time()
        self.warned = False
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.fn()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            log.error("Background job failed")
            self.error = exc
        self.done = True


def _poll():
    time.sleep(YIELD_S)  # hand the GIL to the worker threads
    for job in _JOBS:
        if not job.done and not job.warned and time.time() - job.started > 60:
            job.warned = True
            log.info("Background job still running after 60 s: {}".format(getattr(job.fn, "__name__", job.fn)))
    for job in [j for j in _JOBS if j.done]:
        _JOBS.remove(job)
        if job.callback:
            try:
                job.callback(job.result, job.error)
            except Exception:  # noqa: BLE001
                log.error("Background job callback failed")
    if not _JOBS and _POLL_TIMER is not None:
        _POLL_TIMER.stop()


def run_async(fn, callback=None):
    global _POLL_TIMER
    job = _Job(fn, callback)
    _JOBS.append(job)
    threading.Thread(target=job.run, name="DIMHubJob", daemon=True).start()
    if _POLL_TIMER is None:
        _POLL_TIMER = QtCore.QTimer()
        _POLL_TIMER.setInterval(POLL_MS)
        _POLL_TIMER.timeout.connect(_poll)
    if not _POLL_TIMER.isActive():
        _POLL_TIMER.start()


def run_sync(fn, callback=None):
    """Same contract as run_async, executed inline (tests / preview)."""
    try:
        result, error = fn(), None
    except Exception as exc:  # noqa: BLE001
        result, error = None, exc
    if callback:
        callback(result, error)


# ---------------------------------------------------------------- Hub
class Hub(QtCore.QObject):
    changed = Signal()            # registry, catalog or settings changed
    busy_changed = Signal(str)    # "" when idle
    notify = Signal(str, str)     # level (info|error), message
    runtime_ready = Signal(str)   # a DIM Hub update was downloaded; restart to finish

    def __init__(self):
        super(Hub, self).__init__()
        self.settings = Settings()
        log.set_debug(self.settings.get("Developer", "DebugLogging"))
        self.registry = installer.load_registry()
        self.catalog = catalog.load_cached()
        self.online = None          # None = not checked yet this session
        self.busy = {}              # pkg_id -> label
        self.runtime_staged = False
        self.runner = run_async
        self._tool_globals = {}

    # ------------------------------------------------------------ views
    def catalog_packages(self):
        # Installer-kind tools are listed apart ("installer_packages") so DIM Hub 1.0.x,
        # which cannot install them, never sees them.
        pkgs = self.catalog.get("packages", []) + self.catalog.get("installer_packages", [])
        return {p["id"]: p for p in pkgs if p.get("id")}

    def _view(self, pkg_id, remote, local):
        src = remote or local
        view = {
            "id": pkg_id,
            "name": src.get("name", pkg_id),
            "author": src.get("author", ""),
            "category": categories.current(src.get("category", "")),
            "description": src.get("description", ""),
            "changelog": (remote or {}).get("changelog") or (local or {}).get("changelog") or [],
            "latest": (remote or {}).get("version"),
            "installed": local is not None,
            "installed_version": (local or {}).get("version"),
            "remote": remote,
            "kind": (local or {}).get("kind") or (remote or {}).get("kind") or "python",
            "order": (local or {}).get("order", (remote or {}).get("order")),
            "required": bool((remote or {}).get("required")),
        }
        view["version"] = view["installed_version"] or view["latest"] or "0.0.0"
        view["has_update"] = bool(local and remote and catalog.is_newer(remote["version"], local["version"]))
        if local:
            view["icon"] = installer.icon_path(pkg_id, local)
            view["manuals"] = installer.manual_paths(pkg_id, local)
        else:
            path = catalog.icon_cache_path(remote)
            view["icon"] = path if os.path.isfile(path) else None
            view["manuals"] = {}
        return view

    def discover(self):
        remote = self.catalog_packages()
        return [self._view(pid, r, self.registry.get(pid)) for pid, r in sorted(remote.items(), key=lambda kv: kv[1].get("name", "").lower())]

    def installed(self):
        remote = self.catalog_packages()
        views = [self._view(pid, remote.get(pid), local) for pid, local in self.registry.items()]
        return self.sort_by_toolbar(views)

    def updates(self):
        return [v for v in self.installed() if v["has_update"]]

    def new_tools(self):
        """Catalog tools not installed here and never announced before."""
        known = set(self.settings.get("Updates", "KnownPackages") or [])
        return [v for v in self.discover() if not v["installed"] and v["id"] not in known]

    def is_new(self, pkg_id):
        return pkg_id not in self.registry and pkg_id not in set(self.settings.get("Updates", "KnownPackages") or [])

    def mark_known(self, ids):
        known = set(self.settings.get("Updates", "KnownPackages") or [])
        if set(ids) - known:
            self.settings.set("Updates", "KnownPackages", sorted(known | set(ids)))

    def pending_signature(self):
        rt = self.runtime_update()
        items = ["{}@{}".format(v["id"], v["latest"]) for v in self.updates()]
        items += ["new:{}@{}".format(v["id"], v["latest"]) for v in self.new_tools()]
        if rt:
            items.append("runtime@" + rt["version"])
        return "|".join(sorted(items))

    def _order_of(self, pkg_id):
        order = (self.registry.get(pkg_id) or {}).get("order")
        if order is None:
            order = (self.catalog_packages().get(pkg_id) or {}).get("order")
        return 99 if order is None else int(order)

    def toolbar_order(self):
        """Installed ids in toolbar order: the tool number (NN), as on the DIM Tools toolbar."""
        return sorted(self.registry, key=lambda p: (self._order_of(p), self.registry[p]["name"].lower()))

    def sort_by_toolbar(self, views):
        order = self.toolbar_order()
        return sorted(views, key=lambda v: order.index(v["id"]) if v["id"] in order else 9999)

    def set_toolbar_order(self, ids):
        self.settings.set("Toolbar", "Order", list(ids))
        self.changed.emit()

    def set_hidden(self, pkg_id, hidden):
        current = set(self.settings.get("Toolbar", "Hidden") or [])
        (current.add if hidden else current.discard)(pkg_id)
        self.settings.set("Toolbar", "Hidden", sorted(current))
        if self.sync_suite_entry(pkg_id):
            suitebar.refresh()
        self.changed.emit()

    def sync_suite_entry(self, pkg_id):
        """Write or remove the DIM Tools toolbar button of a single-file tool so it
        matches the registry and the Hidden setting. Returns True if it changed.
        Installer-kind tools manage their own button."""
        entry = self.registry.get(pkg_id)
        if not entry or entry.get("kind") == "installer" or self.is_hidden(pkg_id):
            return suitebar.remove_entry(pkg_id)
        from . import macros
        suitebar.ensure_toolbar()
        category = (self.catalog_packages().get(pkg_id) or entry).get("category", "")
        return suitebar.write_entry(pkg_id, macros.macro_name(pkg_id), entry["name"], entry["version"],
                                    installer.icon_path(pkg_id, entry), self._order_of(pkg_id), category)

    def sync_suite_toolbar(self):
        """Bring every DIM Hub button on the DIM Tools toolbar in line (start-up,
        first run after updating from DIM Hub 1.0.x). Rebuilds the bar if needed."""
        changed = False
        if suitebar.entries() and suitebar.ensure_toolbar_upgraded():
            changed = True   # a newer shared toolbar module was installed: rebuild with it
        for pid in set(self.registry) | set(suitebar.hub_entry_ids()):
            if pid not in self.registry:
                changed = suitebar.remove_entry(pid) or changed
            else:
                changed = self.sync_suite_entry(pid) or changed
        if changed:
            suitebar.refresh()
        return changed

    def is_hidden(self, pkg_id):
        return pkg_id in (self.settings.get("Toolbar", "Hidden") or [])

    def categories(self):
        cats = set(v["category"] for v in self.discover()) | set(v["category"] for v in self.installed())
        return sorted(c for c in cats if c)

    def runtime_update(self):
        info = self.catalog.get("runtime") or {}
        if info.get("version") and info.get("url") and catalog.is_newer(info["version"], RUNTIME_VERSION):
            return info
        return None

    # ------------------------------------------------------------ actions
    def _set_busy(self, pkg_id, label):
        if label:
            self.busy[pkg_id] = label
        else:
            self.busy.pop(pkg_id, None)
        self.busy_changed.emit(label or "")
        self.changed.emit()

    def refresh(self, callback=None):
        url = self.settings.get("Updates", "CatalogUrl")
        self.busy_changed.emit("Checking catalog...")

        def done(result, error):
            if result:
                self.catalog, self.online = result
                self.settings.set("Updates", "LastCheckUtc", datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"))
                log.info("Catalog check: {} tool(s), {}, {} update(s), {} new".format(
                    len(self.catalog_packages()), "online" if self.online else "offline (cached)",
                    len(self.updates()), len(self.new_tools())))
                self.remove_retired()
            else:
                log.info("Catalog check failed: {}".format(error))
            self.busy_changed.emit("")
            self.changed.emit()
            if callback:
                callback(result, error)

        self.runner(lambda: catalog.fetch(url), done)

    def install(self, pkg_id, callback=None, _retried=False):
        remote = self.catalog_packages().get(pkg_id)
        if not remote:
            self.notify.emit("error", "{} is not in the catalog.".format(pkg_id))
            return
        need = remote.get("min_max_version")
        year = host.max_year()
        if need and year and year < int(need):
            self.notify.emit("error", "{} needs 3ds Max {} or newer.".format(remote["name"], need))
            return
        verb = "Updating" if pkg_id in self.registry else "Installing"
        self._set_busy(pkg_id, verb)

        def done(staged, error):
            if error is not None and not _retried:
                # Usually a catalog older than the files on GitHub (a publish happened
                # since the last check): reload the catalog and try once more.
                log.info("Install of {} failed ({}); reloading catalog and retrying".format(pkg_id, error))
                self._set_busy(pkg_id, None)
                self.refresh(lambda *_: self.install(pkg_id, callback, _retried=True))
                return
            if error is None:
                try:
                    self._reset_tool(pkg_id)
                    installer.activate(pkg_id, staged, remote)
                    self.registry = installer.load_registry()
                    if self.sync_suite_entry(pkg_id) or remote.get("kind") == "installer":
                        suitebar.refresh()
                except Exception as exc:  # noqa: BLE001
                    log.error("Activate failed")
                    error = exc
            self.registry = installer.load_registry()
            self._set_busy(pkg_id, None)
            if error is None:
                self.notify.emit("info", "{} {} installed.".format(remote["name"], remote["version"]))
            else:
                self.notify.emit("error", "Could not install {}: {}".format(remote["name"], error))
            if callback:
                callback(error is None, error)

        self.runner(lambda: installer.fetch_package(remote), done)

    def missing_required(self):
        """Catalog tools marked required that are not installed yet."""
        return [p["id"] for p in self.catalog_packages().values() if p.get("required") and p["id"] not in self.registry]

    def install_many(self, ids, callback=None):
        ids = list(ids)

        def step(ok=None, err=None):
            if not ids:
                if callback:
                    callback(True, None)
                return
            self.install(ids.pop(0), step)

        step()

    def uninstall(self, pkg_id):
        name = self.registry.get(pkg_id, {}).get("name", pkg_id)
        if pkg_id in [p["id"] for p in self.catalog_packages().values() if p.get("required")]:
            self.notify.emit("info", "{} is part of every DIM workstation and stays installed.".format(name))
            return False
        try:
            result = installer.uninstall(pkg_id)
        except Exception as exc:  # noqa: BLE001
            log.error("Uninstall failed: " + pkg_id)
            self.notify.emit("error", "Could not uninstall {}: {}".format(name, exc))
            return False
        self._tool_globals.pop(pkg_id, None)
        self.registry = installer.load_registry()
        if result != installer.CANCELLED:
            suitebar.refresh()
        self.changed.emit()
        if result == installer.CANCELLED:
            self.notify.emit("info", "Uninstall of {} was cancelled.".format(name))
            return False
        if result == installer.FILES_LEFT:
            self.notify.emit("info", "{} removed from DIM Hub. It has no uninstaller, so its installed files stay.".format(name))
        else:
            self.notify.emit("info", "{} removed.".format(name))
        return True

    def remove_retired(self):
        """Clean up tools that were taken off DIM Hub but are still installed here."""
        available = self.catalog_packages()
        removed = []
        for item in self.catalog.get("retired") or []:
            try:
                if item.get("id") not in available and installer.remove_retired(item):
                    self._tool_globals.pop(item["id"], None)
                    removed.append(item.get("name", item["id"]))
            except Exception:  # noqa: BLE001
                log.error("Could not remove a retired tool")
        if removed:
            self.registry = installer.load_registry()
            suitebar.refresh()
            self.notify.emit("info", "No longer on DIM Hub, removed: {}.".format(", ".join(removed)))
        return removed

    def update_runtime(self, callback=None, _retried=False):
        info = self.runtime_update()
        if not info:
            return

        def done(staged, error):
            if error is not None and not _retried:
                log.info("DIM Hub update failed ({}); reloading catalog and retrying".format(error))
                self.refresh(lambda *_: self.update_runtime(callback, _retried=True))
                return
            if error is None:
                try:
                    installer.activate_runtime(staged)
                    self.runtime_staged = True
                    self.notify.emit("info", "DIM Hub {} downloaded. Restart 3ds Max to finish.".format(info["version"]))
                    self.runtime_ready.emit(info["version"])
                except Exception as exc:  # noqa: BLE001
                    error = exc
            if error is not None:
                self.notify.emit("error", "Runtime update failed: {}".format(error))
            self.changed.emit()
            if callback:
                callback(error is None, error)

        self.runner(lambda: installer.fetch_runtime(info), done)

    def _reset_tool(self, pkg_id):
        """After an update the next Run must load the new code, without restarting
        3ds Max: close any window the old version left open and drop its state."""
        g = self._tool_globals.pop(pkg_id, None)
        if not g:
            return
        from .qt import QtWidgets
        for value in list(g.values()):
            if isinstance(value, QtWidgets.QWidget):
                try:
                    value.close()
                except RuntimeError:  # already deleted on the C++ side
                    pass
        log.info("Reset " + pkg_id + " for the new version")

    def run(self, pkg_id):
        """Execute a tool. Each tool keeps one persistent globals dict, so a
        tool that closes its previous window on relaunch keeps working."""
        entry = self.registry.get(pkg_id)
        if not entry:
            self.notify.emit("error", "{} is not installed.".format(pkg_id))
            return
        if entry.get("kind") == "installer":
            bar = entry.get("toolbar") or {}
            if not bar.get("macro"):
                self.notify.emit("info", "{} runs from its own button or menu in 3ds Max.".format(entry["name"]))
                return
            error = host.run_macro(bar.get("category", "DIM Tools"), bar["macro"])
            if error:
                self.notify.emit("error", "{} failed to start: {}".format(entry["name"], error))
            elif not host.IN_MAX:
                self.notify.emit("info", "Preview mode: {} would start in 3ds Max.".format(entry["name"]))
            return
        path = os.path.join(paths.package_dir(pkg_id), entry["entry"])
        if not host.IN_MAX:
            log.info("Preview mode: would run " + path)
            self.notify.emit("info", "Preview mode: {} would start in 3ds Max.".format(entry["name"]))
            return
        try:
            if path.lower().endswith(".py"):
                with open(path, "rb") as fh:  # bytes: honours any coding declaration
                    code = compile(fh.read(), path, "exec")
                g = self._tool_globals.setdefault(pkg_id, {"__name__": "__main__", "__builtins__": __builtins__})
                g["__file__"] = path
                folder = os.path.dirname(path)
                if folder not in sys.path:
                    sys.path.insert(0, folder)
                exec(code, g)
            else:  # .ms / .mse
                host.file_in(path)
            log.info("Ran " + pkg_id)
        except Exception as exc:  # noqa: BLE001
            log.error("Run failed: " + pkg_id)
            self.notify.emit("error", "{} failed to start: {}".format(entry["name"], exc))

    @staticmethod
    def open_path(path):
        if path and os.path.exists(path):
            if sys.platform.startswith("win"):
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", path])

    def update_due(self):
        last = self.settings.get("Updates", "LastCheckUtc")
        if not last:
            return True
        try:
            then = datetime.datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return True
        hours = float(self.settings.get("Updates", "FrequencyHours") or 24)
        return datetime.datetime.utcnow() - then >= datetime.timedelta(hours=hours)
