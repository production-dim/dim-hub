"""DIM Hub - package manager for the DIM Studio 3ds Max tools.

Listener API:
    import dimhub
    dimhub.open_manager()                       # or tab="discover", settings_page="toolbar"
    dimhub.install("viewport capture")          # fuzzy name / id
    dimhub.run("viewport_capture")
    dimhub.check_updates()
"""

import os

from . import host, installer, log, macros, paths, toolbar
from .qt import QtCore, QtGui, QtWidgets
from .version import APP_NAME, RUNTIME_VERSION

__version__ = RUNTIME_VERSION

_hub = None
_manager = None


def get_hub():
    global _hub
    if _hub is None:
        host.warm_dirs()  # main thread: background jobs then never touch pymxs
        from .hub import Hub
        _hub = Hub()
        _hub.runtime_ready.connect(show_restart_prompt)
    return _hub


_restart_dialog = None


def show_restart_prompt(version):
    """Offer to restart 3ds Max now that a DIM Hub update is staged."""
    global _restart_dialog
    from .ui import theme
    from .ui.dialogs import RestartDialog
    hub = get_hub()
    _restart_dialog = RestartDialog(hub, theme.get(hub.settings.get("Themes", "Manager")), version, host.main_window())
    _restart_dialog.show()
    _restart_dialog.raise_()
    _restart_dialog.activateWindow()
    return _restart_dialog


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def open_manager(tab=None, settings_page=None):
    global _manager
    _app()
    hub = get_hub()
    if _manager is None:
        from .ui.manager import ManagerWindow
        _manager = ManagerWindow(hub, host.main_window())
        if hub.online is None:
            hub.refresh()
    if tab:
        _manager.select_tab(tab)
    _manager.show()
    _manager.raise_()
    _manager.activateWindow()
    if settings_page:
        _manager.open_settings(settings_page)
    return _manager


def _resolve(name):
    hub = get_hub()
    pool = {v["id"]: v for v in hub.discover() + hub.installed()}
    key = name.strip().lower()
    if key in pool:
        return key
    words = set(key.replace("_", " ").split())
    for pid, v in pool.items():
        hay = set((v["name"] + " " + pid).lower().replace("_", " ").split())
        if words and words <= hay:
            return pid
    return None


def run(pkg_id):
    get_hub().run(pkg_id)


def install(name, show_notification=True):
    hub = get_hub()

    def go(*_):
        pid = _resolve(name)
        if not pid:
            host.prompt("DIM Hub: no tool matches '{}'".format(name))
            return
        hub.install(pid, (lambda ok, err: host.prompt("DIM Hub: {} {}".format(pid, "installed" if ok else "failed"))) if show_notification else None)

    if not hub.catalog_packages():
        hub.refresh(go)
    else:
        go()


def check_updates():
    hub = get_hub()

    def done(*_):
        if not show_update_notice(force=True):
            host.prompt("DIM Hub: everything is up to date.")

    hub.refresh(done)


def _write_brand_icon():
    from .ui import icons, theme
    path = os.path.join(paths.data_dir(), "dimhub_icon.png")
    try:
        icons.logo_pixmap(theme.get(theme.DEFAULT), 64).toImage().save(path, "PNG")
    except Exception:
        log.error("Could not write the DIM Hub icon")
    return path


_notice = None
_timer = None
CHECK_TICK_MS = 15 * 60 * 1000   # wake every 15 min; a real check runs when FrequencyHours has passed


def show_update_notice(force=False):
    """Pop the corner notification if anything is pending. Returns True if shown.

    force=True (3ds Max start, manual check) shows it even if this exact set of
    updates was already announced; the hourly check only announces changes."""
    global _notice
    hub = get_hub()
    s = hub.settings
    updates = hub.updates() if s.get("Updates", "AutoCheckPackages") else []
    new_tools = hub.new_tools() if s.get("Updates", "AutoCheckPackages") else []
    runtime_info = hub.runtime_update() if s.get("Updates", "AutoCheckRuntime") and not hub.runtime_staged else None
    if not (updates or new_tools or runtime_info) or not s.get("Updates", "Notifications"):
        return False
    signature = hub.pending_signature()
    if not force and signature == s.get("Updates", "LastNotified"):
        return False
    s.set("Updates", "LastNotified", signature)

    from .ui import theme
    from .ui.notice import UpdateNotice
    if _notice is not None:
        try:
            _notice.close()
        except RuntimeError:
            pass
    _notice = UpdateNotice(theme.get(s.get("Themes", "Manager")), updates, new_tools, runtime_info, host.main_window())

    def update_all():
        hub.install_many([v["id"] for v in updates])
        if runtime_info:
            hub.update_runtime()

    _notice.update_all.connect(update_all)
    _notice.open_hub.connect(lambda: open_manager(tab="updates" if (updates or runtime_info) else "discover"))
    _notice.show_in_corner(host.main_window())
    log.info("Update notice: " + signature)
    return True


def _background_update_check(force=False):
    hub = get_hub()
    s = hub.settings
    if not (s.get("Updates", "AutoCheckPackages") or s.get("Updates", "AutoCheckRuntime")):
        return
    if not force and not hub.update_due():
        return

    def done(result, _error):
        if not result:
            return
        toolbar.schedule_refresh(hub)
        required = hub.missing_required()
        if required:
            # Tools every DIM workstation must have (e.g. DIM Auto Collect): installed without asking.
            names = ", ".join(p["name"] for p in hub.catalog_packages().values() if p["id"] in required)
            hub.install_many(required, lambda *_: toolbar.refresh(hub))
            host.prompt("DIM Hub: installing {}...".format(names))
            return
        if s.get("Updates", "AutoInstallPackages") and hub.updates():
            hub.install_many([v["id"] for v in hub.updates()], lambda *_: toolbar.refresh(hub))
            host.prompt("DIM Hub: installing {} tool update(s)...".format(len(hub.updates())))
            return
        show_update_notice(force=force)

    hub.refresh(done)


def _start_timer():
    global _timer
    if _timer is None:
        _timer = QtCore.QTimer()
        _timer.setInterval(CHECK_TICK_MS)
        _timer.timeout.connect(lambda: _background_update_check(force=False))
        _timer.start()


def startup():
    """Called from scripts/startup/dimhub_startup.ms on every 3ds Max launch."""
    try:
        _app()
        installer.cleanup_leftovers()
        hub = get_hub()
        macros.write_manager_macro(_write_brand_icon())
        for pid, entry in hub.registry.items():
            if entry.get("kind") != "installer" and not os.path.isfile(macros.macro_path(pid)):
                macros.write_package_macro(pid, entry["name"], entry["version"], installer.icon_path(pid, entry))
        # Tool buttons live on the shared DIM Tools toolbar (also moves them there on
        # the first start after updating from DIM Hub 1.0.x).
        try:
            hub.sync_suite_toolbar()
        except Exception:  # noqa: BLE001
            log.error("DIM Tools toolbar sync failed")
        if not hub.settings.get("General", "AutoStart"):
            log.info("Startup: AutoStart off, only macros registered")
            return
        hub.changed.connect(lambda: toolbar.schedule_refresh(hub))
        QtCore.QTimer.singleShot(500, lambda: toolbar.schedule_refresh(hub))
        toolbar.attach_suite_bars_soon(hub)
        first_run = os.path.join(paths.data_dir(), "first_run")  # left by DIM_Hub_Setup.exe
        if os.path.isfile(first_run):
            os.remove(first_run)
            QtCore.QTimer.singleShot(1500, lambda: open_manager(tab="discover"))
        elif hub.settings.get("General", "OpenManagerOnStartup"):
            QtCore.QTimer.singleShot(1500, open_manager)
        # Every 3ds Max start: check now and remind about anything pending.
        QtCore.QTimer.singleShot(8000, lambda: _background_update_check(force=True))
        _start_timer()
        log.info("Startup complete, runtime " + RUNTIME_VERSION)
    except Exception:
        log.error("Startup failed")
        raise


def after_install():
    """Called once by the .mzp installer."""
    startup()
    open_manager(tab="discover")
    host.prompt("{} {} installed.".format(APP_NAME, RUNTIME_VERSION))
