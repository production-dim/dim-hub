"""Settings, package details and Toolbar Configurator dialogs."""

import os

from .. import host, paths
from .. import log as hublog
from ..qt import QtCore, QtGui, QtWidgets, Qt, Signal
from ..version import APP_NAME, REPO_URL, RUNTIME_VERSION, DEFAULT_CATALOG_URL
from . import icons, theme as themes
from .cards import tool_pixmap
from .widgets import SwitchRow, category_chip


# ====================================================================== frame
class FramedDialog(QtWidgets.QDialog):
    """Frameless dark dialog with its own title row and close button (draggable)."""

    def __init__(self, title, t, object_name, parent=None, size=(1000, 700)):
        super(FramedDialog, self).__init__(parent)
        self.t = t
        self.setObjectName(object_name)
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.resize(*size)
        self.setStyleSheet(themes.qss(t))
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.frame = QtWidgets.QFrame()
        self.frame.setObjectName("dialogFrame")
        outer.addWidget(self.frame)
        lay = QtWidgets.QVBoxLayout(self.frame)
        lay.setContentsMargins(1, 1, 1, 1)
        lay.setSpacing(0)
        self.header = QtWidgets.QWidget()
        self.header.setObjectName("dialogHeader")
        hl = QtWidgets.QHBoxLayout(self.header)
        hl.setContentsMargins(20, 14, 12, 14)
        lab = QtWidgets.QLabel(title)
        lab.setObjectName("dialogTitle")
        hl.addWidget(lab)
        hl.addStretch(1)
        close = QtWidgets.QPushButton()
        close.setObjectName("closeButton")
        close.setFixedSize(30, 30)
        close.setIcon(icons.icon("x", t["text_dim"], 16))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close)
        hl.addWidget(close)
        lay.addWidget(self.header)
        self.body = QtWidgets.QWidget()
        lay.addWidget(self.body, 1)
        self._drag = None

    def mousePressEvent(self, e):
        pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        if e.button() == Qt.LeftButton and pos.y() <= self.header.height():
            self._drag = (e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()) - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            g = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.move(g - self._drag)

    def mouseReleaseEvent(self, _e):
        self._drag = None


def _label(text, name):
    lab = QtWidgets.QLabel(text)
    lab.setObjectName(name)
    lab.setWordWrap(True)
    return lab


def _combo(items, current):
    c = QtWidgets.QComboBox()
    for key, label in items:
        c.addItem(label, key)
    idx = c.findData(current)
    c.setCurrentIndex(idx if idx >= 0 else 0)
    return c


# ====================================================================== settings
PAGES = ("General", "Updates", "Toolbar", "Themes", "Developer", "About", "Uninstall")


class SettingsDialog(FramedDialog):
    theme_changed = Signal()

    def __init__(self, hub, parent=None):
        t = themes.get(hub.settings.get("Themes", "Manager"))
        super(SettingsDialog, self).__init__("Settings", t, "settingsDialog", parent)
        self.hub = hub
        self.s = hub.settings
        lay = QtWidgets.QHBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        nav_host = QtWidgets.QWidget()
        nav_host.setObjectName("settingsNavHost")
        nav_host.setAttribute(Qt.WA_StyledBackground, True)
        nav_host.setFixedWidth(160)
        nl = QtWidgets.QVBoxLayout(nav_host)
        nl.setContentsMargins(0, 0, 0, 0)
        self.nav = QtWidgets.QListWidget()
        self.nav.setObjectName("settingsNav")
        for name in PAGES:
            item = QtWidgets.QListWidgetItem(name)
            if name == "Uninstall":
                item.setForeground(QtGui.QColor(t["danger"]))
            self.nav.addItem(item)
        nl.addWidget(self.nav)
        lay.addWidget(nav_host)

        self.stack = QtWidgets.QStackedWidget()
        for name in PAGES:
            self.stack.addWidget(getattr(self, "_page_" + name.lower())())
        lay.addWidget(self.stack, 1)
        self.nav.currentRowChanged.connect(self._on_page)
        self.nav.setCurrentRow(0)

    def _on_page(self, row):
        self.stack.setCurrentIndex(row)
        danger = PAGES[row] == "Uninstall"
        self.nav.setStyleSheet(
            "QListWidget#settingsNav::item:selected {{ background: {}; color: {}; }}".format(
                self.t["danger_fill"] if danger else self.t["accent_fill"],
                self.t["danger"] if danger else self.t["accent_light"]))

    def select_page(self, name):
        for i, n in enumerate(PAGES):
            if n.lower() == name.lower():
                self.nav.setCurrentRow(i)

    # ---------------------------------------------------------------- helpers
    def _page(self, title, text=None):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)
        lay.addWidget(_label(title, "pageTitle"))
        if text:
            lay.addWidget(_label(text, "pageText"))
        return w, lay

    def _switch(self, lay, text, section, key, on_change=None):
        row = SwitchRow(self.t, text, bool(self.s.get(section, key)))

        def changed(v):
            self.s.set(section, key, bool(v))
            if on_change:
                on_change(v)
            self.hub.changed.emit()

        row.toggled.connect(changed)
        lay.addWidget(row)
        return row

    def _combo_field(self, lay, label, items, section, key, on_change=None, cast=str):
        lay.addSpacing(4)
        lay.addWidget(_label(label, "fieldLabel"))
        c = _combo(items, self.s.get(section, key))

        def changed(_i):
            self.s.set(section, key, cast(c.currentData()))
            if on_change:
                on_change()
            self.hub.changed.emit()

        c.currentIndexChanged.connect(changed)
        lay.addWidget(c)
        return c

    # ---------------------------------------------------------------- pages
    def _page_general(self):
        w, lay = self._page("General")
        self._switch(lay, "Load DIM Hub when 3ds Max starts", "General", "AutoStart")
        self._switch(lay, "Open the Manager when 3ds Max starts", "General", "OpenManagerOnStartup")
        self._switch(lay, "Show descriptions on Installed cards", "General", "FullCards")
        lay.addStretch(1)
        return w

    def _page_updates(self):
        w, lay = self._page("Updates", "DIM Hub checks for updated and new tools every time 3ds Max starts and while it is open, "
                                       "then shows a notification so you can update when it suits you. Installed tools keep working offline.")
        self._switch(lay, "Check for tool updates and new tools", "Updates", "AutoCheckPackages")
        self._switch(lay, "Check for DIM Hub updates", "Updates", "AutoCheckRuntime")
        self._switch(lay, "Show update notifications", "Updates", "Notifications")
        self._switch(lay, "Install tool updates without asking", "Updates", "AutoInstallPackages")
        self._combo_field(lay, "While 3ds Max is open, check every", [(1, "1 hour"), (3, "3 hours"), (6, "6 hours"), (12, "12 hours"), (24, "24 hours")],
                          "Updates", "FrequencyHours", cast=int)
        lay.addSpacing(4)
        lay.addWidget(_label("Catalog URL", "fieldLabel"))
        row = QtWidgets.QHBoxLayout()
        self.url = QtWidgets.QLineEdit(self.s.get("Updates", "CatalogUrl"))
        self.url.editingFinished.connect(lambda: self.s.set("Updates", "CatalogUrl", self.url.text().strip() or DEFAULT_CATALOG_URL))
        reset = QtWidgets.QPushButton("Reset")
        reset.setObjectName("ghostButton")
        reset.clicked.connect(lambda: (self.url.setText(DEFAULT_CATALOG_URL), self.s.set("Updates", "CatalogUrl", DEFAULT_CATALOG_URL)))
        row.addWidget(self.url, 1)
        row.addWidget(reset)
        lay.addLayout(row)
        last = self.s.get("Updates", "LastCheckUtc") or "never"
        lay.addWidget(_label("Last checked: {}".format(last.replace("T", " ").replace("Z", " UTC")), "pageText"))
        lay.addStretch(1)
        return w

    def _page_toolbar(self):
        w, lay = self._page("Toolbar", "Tool buttons sit on one toolbar per category: Utilities, Modeling, Camera and Materials.")
        self._switch(lay, "Show the DIM Hub toolbar", "Toolbar", "Visible", lambda _v: self._toolbar_refresh())
        self._combo_field(lay, "Button size", [("large", "Large"), ("medium", "Medium"), ("small", "Small"), ("icon", "Icon only")],
                          "Toolbar", "ButtonSize", self._toolbar_refresh)
        self._combo_field(lay, "Button title", [("name", "Tool name"), ("none", "No title")], "Toolbar", "TitleMode", self._toolbar_refresh)
        self._combo_field(lay, "Button subtitle", [("version", "Version"), ("author", "Author"), ("none", "Nothing")],
                          "Toolbar", "SubtitleMode", self._toolbar_refresh)
        self._combo_field(lay, "Dock position", [("top", "Top"), ("left", "Left"), ("right", "Right"), ("bottom", "Bottom")],
                          "Toolbar", "DockPosition", self._toolbar_refresh)
        lay.addSpacing(8)
        b = QtWidgets.QPushButton("Open Toolbar Configurator")
        b.setObjectName("ghostButton")
        b.setIcon(icons.icon("panel", self.t["text"], 16))
        b.clicked.connect(lambda: ToolbarDialog(self.hub, self.t, self.parent()).show())
        lay.addWidget(b, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return w

    def _toolbar_refresh(self):
        from .. import toolbar
        toolbar.refresh(self.hub)

    def _page_themes(self):
        w, lay = self._page("Themes", "Choose independent themes for the Manager and the docked toolbar.")
        items = [(k, v["label"]) for k, v in themes.THEMES.items()]
        self._combo_field(lay, "Manager theme", items, "Themes", "Manager", self.theme_changed.emit)
        self._combo_field(lay, "Toolbar theme", items, "Toolbar", "Theme", self._toolbar_refresh)
        lay.addWidget(_label("Reopen Settings to see a new Manager theme here.", "pageText"))
        lay.addStretch(1)
        return w

    def _page_developer(self):
        w, lay = self._page("Developer")
        self._switch(lay, "Enable developer mode", "Developer", "Enabled")
        self._switch(lay, "Enable debug logging", "Developer", "DebugLogging", hublog.set_debug)
        lay.addWidget(_label("Developer settings affect DIM Hub diagnostics only. Tool manifests remain read-only.", "pageText"))
        row = QtWidgets.QHBoxLayout()
        b1 = QtWidgets.QPushButton("Open logs folder")
        b2 = QtWidgets.QPushButton("Use a local catalog...")
        for b in (b1, b2):
            b.setObjectName("ghostButton")
            row.addWidget(b)
        row.addStretch(1)
        b1.clicked.connect(lambda: self.hub.open_path(paths.logs_dir()))
        b2.clicked.connect(self._pick_local_catalog)
        lay.addSpacing(6)
        lay.addLayout(row)
        lay.addStretch(1)
        return w

    def _pick_local_catalog(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Choose catalog.json", "", "Catalog (*.json)")
        if path:
            self.s.set("Updates", "CatalogUrl", path)
            self.url.setText(path)
            self.hub.refresh()

    def _page_about(self):
        w, lay = self._page("About DIM Hub")
        lay.addWidget(_label("DIM Hub Runtime " + RUNTIME_VERSION, "fieldLabel"))
        lay.addWidget(_label(
            "DIM Hub is the home of the DIM Studio tools for Autodesk 3ds Max. It keeps every "
            "workstation on the same versions, installs new tools in one click and puts them all "
            "on one toolbar per category.", "pageText"))
        lay.addWidget(_label(
            "Tools are published to the DIM Hub catalog on GitHub. Each update is checked against "
            "its checksum before it replaces the previous version, and your tool settings are kept.", "pageText"))
        link = QtWidgets.QLabel('<a href="{0}" style="color:{1};text-decoration:none">{0}</a>'.format(REPO_URL, self.t["accent"]))
        link.setOpenExternalLinks(True)
        lay.addWidget(link)
        b = QtWidgets.QPushButton("Copy Runtime info")
        b.setObjectName("ghostButton")
        b.setIcon(icons.icon("copy", self.t["text"], 16))
        b.clicked.connect(self._copy_info)
        lay.addSpacing(6)
        lay.addWidget(b, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return w

    def _copy_info(self):
        lines = [
            "DIM Hub Runtime " + RUNTIME_VERSION,
            host.max_version_label(),
            "Hub folder: " + paths.hub_root(),
            "Catalog: " + str(self.s.get("Updates", "CatalogUrl")),
            "Installed: " + ", ".join("{} {}".format(k, v["version"]) for k, v in sorted(self.hub.registry.items())),
        ]
        QtWidgets.QApplication.clipboard().setText("\n".join(lines))

    def _page_uninstall(self):
        w, lay = self._page("Uninstall DIM Hub",
                            "Remove the DIM Hub runtime, Manager, toolbar, startup entry, settings and installed tools from this 3ds Max.")
        box = QtWidgets.QFrame()
        box.setObjectName("infoBox")
        bl = QtWidgets.QVBoxLayout(box)
        bl.setContentsMargins(14, 12, 14, 12)
        bl.addWidget(_label("Your scenes are safe.", "infoTitle"))
        bl.addWidget(_label("Uninstalling DIM Hub does not modify your .max scene files. Tool settings stored in your "
                            "usermacros folder are kept. You can install DIM Hub again at any time.", "infoText"))
        lay.addWidget(box)
        for i, step in enumerate(("Save your current work.", "Click Uninstall DIM Hub and confirm.",
                                  "The Manager closes and a message confirms when removal is finished."), 1):
            lay.addWidget(_label("{}.  {}".format(i, step), "fieldLabel"))
        b = QtWidgets.QPushButton("Uninstall DIM Hub")
        b.setObjectName("dangerButton")
        b.setIcon(icons.icon("trash", self.t["danger"], 16))
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self._uninstall)
        lay.addSpacing(6)
        lay.addWidget(b, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return w

    def _uninstall(self):
        if QtWidgets.QMessageBox.question(self, APP_NAME, "Uninstall DIM Hub and all tools it installed?") != QtWidgets.QMessageBox.Yes:
            return
        from .. import uninstall
        self.close()
        if self.parent():
            self.parent().close()
        uninstall.run(self.hub)


# ====================================================================== details
class DetailsDialog(FramedDialog):
    def __init__(self, hub, view, t, parent=None):
        super(DetailsDialog, self).__init__(view["name"], t, "detailsDialog", parent, size=(720, 620))
        self.hub, self.view = hub, view
        lay = QtWidgets.QVBoxLayout(self.body)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(14)

        top = QtWidgets.QHBoxLayout()
        top.setSpacing(16)
        tile = QtWidgets.QLabel()
        tile.setObjectName("iconTile")
        tile.setFixedSize(80, 80)
        tile.setAlignment(Qt.AlignCenter)
        tile.setPixmap(tool_pixmap(view, t, 60))
        top.addWidget(tile)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(4)
        name = QtWidgets.QLabel(view["name"])
        name.setObjectName("appTitle")
        col.addWidget(name)
        parts = ["v" + view["version"], view["author"] or "DIM Studio"]
        if view["has_update"]:
            parts.append("v{} available".format(view["latest"]))
        col.addWidget(_label("  ·  ".join(parts), "muted"))
        chips = QtWidgets.QHBoxLayout()
        chips.addWidget(category_chip(view["category"]))
        if view["installed"]:
            c2 = QtWidgets.QLabel("Installed")
            c2.setObjectName("chipAccent")
            chips.addWidget(c2)
        chips.addStretch(1)
        col.addLayout(chips)
        top.addLayout(col, 1)
        lay.addLayout(top)

        actions = QtWidgets.QHBoxLayout()
        actions.setSpacing(10)

        def btn(text, icon_name, name, fn, color=None):
            b = QtWidgets.QPushButton(text)
            b.setObjectName(name)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(icons.icon(icon_name, color or t["accent_light"], 16))
            b.clicked.connect(fn)
            actions.addWidget(b)

        if view["installed"]:
            btn("Run", "play", "primaryButton", lambda: hub.run(view["id"]))
            if view["has_update"]:
                btn("Update", "update", "primaryButton", lambda: (hub.install(view["id"]), self.close()))
            for lang, path in sorted(view.get("manuals", {}).items()):
                btn("Manual " + lang.upper(), "book", "ghostButton", lambda _=False, p=path: hub.open_path(p), t["text"])
            actions.addStretch(1)
            btn("Uninstall", "trash", "dangerButton", self._uninstall, t["danger"])
        else:
            btn("Install", "download", "primaryButton", lambda: (hub.install(view["id"]), self.close()))
            actions.addStretch(1)
        lay.addLayout(actions)

        lay.addWidget(_label("Description", "pageTitle"))
        lay.addWidget(_label(view["description"] or "No description yet.", "pageText"))
        lay.addWidget(_label("Changelog", "pageTitle"))
        log = QtWidgets.QTextBrowser()
        html = []
        for entry in view.get("changelog") or []:
            html.append("<p style='margin:0 0 4px 0'><b style='color:{}'>v{}</b> <span style='color:{}'>{}</span></p><ul style='margin-top:0'>".format(
                t["accent_light"], entry.get("version", ""), t["text_muted"], entry.get("date", "")))
            html += ["<li>{}</li>".format(n) for n in entry.get("notes", [])]
            html.append("</ul>")
        log.setHtml("".join(html) or "<p>No changelog yet.</p>")
        lay.addWidget(log, 1)

    def _uninstall(self):
        if QtWidgets.QMessageBox.question(self, "Uninstall", "Remove {}?".format(self.view["name"])) == QtWidgets.QMessageBox.Yes:
            self.hub.uninstall(self.view["id"])
            self.close()


# ====================================================================== toolbar configurator
class ToolbarDialog(FramedDialog):
    def __init__(self, hub, t, parent=None):
        super(ToolbarDialog, self).__init__("Toolbar Configurator", t, "toolbarDialog", parent, size=(560, 600))
        self.hub = hub
        lay = QtWidgets.QVBoxLayout(self.body)
        lay.setContentsMargins(22, 18, 22, 20)
        lay.setSpacing(12)
        lay.addWidget(_label("Tick the tools to show on their category toolbar. Buttons follow the tool number (00, 01, 02...). "
                             "Tools with their own installer always keep their button.", "pageText"))
        self.list = QtWidgets.QListWidget()
        self.list.setObjectName("toolbarList")
        self.list.setIconSize(QtCore.QSize(28, 28))
        hidden = set(hub.settings.get("Toolbar", "Hidden") or [])
        for v in hub.installed():
            item = QtWidgets.QListWidgetItem(QtGui.QIcon(tool_pixmap(v, t, 28)), "{}    v{}".format(v["name"], v["version"]))
            item.setData(Qt.UserRole, v["id"])
            if v.get("kind") == "installer":
                item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable & ~Qt.ItemIsEnabled)
                item.setCheckState(Qt.Checked)
            else:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked if v["id"] in hidden else Qt.Checked)
            self.list.addItem(item)
        lay.addWidget(self.list, 1)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(_label("Button size", "fieldLabel"))
        self.size = _combo([("large", "Large"), ("medium", "Medium"), ("small", "Small"), ("icon", "Icon only")],
                           hub.settings.get("Toolbar", "ButtonSize"))
        row.addWidget(self.size, 1)
        lay.addLayout(row)

        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch(1)
        cancel = QtWidgets.QPushButton("Cancel")
        cancel.setObjectName("ghostButton")
        cancel.clicked.connect(self.close)
        save = QtWidgets.QPushButton("Save")
        save.setObjectName("primaryButton")
        save.setIcon(icons.icon("check", t["accent_light"], 16))
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        lay.addLayout(buttons)

    def _save(self):
        order, hidden = [], []
        for i in range(self.list.count()):
            item = self.list.item(i)
            pid = item.data(Qt.UserRole)
            order.append(pid)
            if item.checkState() != Qt.Checked:
                hidden.append(pid)
        s = self.hub.settings
        s.set("Toolbar", "Hidden", hidden, save=False)
        s.set("Toolbar", "ButtonSize", self.size.currentData(), save=False)
        self.hub.set_toolbar_order(order)
        self.hub.sync_suite_toolbar()
        from .. import toolbar
        toolbar.refresh(self.hub)
        self.close()


class RestartDialog(FramedDialog):
    """Shown when a DIM Hub update has been downloaded: restart 3ds Max now or later."""

    def __init__(self, hub, t, version, parent=None):
        super(RestartDialog, self).__init__("DIM Hub {} is ready".format(version), t, "restartDialog", parent, size=(520, 230))
        lay = QtWidgets.QVBoxLayout(self.body)
        lay.setContentsMargins(24, 18, 24, 20)
        lay.setSpacing(14)
        lay.addWidget(_label("Restart 3ds Max to finish the update. You will be asked to save your scene "
                             "first, and 3ds Max reopens with the same scene.", "pageText"))
        lay.addStretch(1)
        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        later = QtWidgets.QPushButton("Later")
        later.setObjectName("ghostButton")
        later.setCursor(Qt.PointingHandCursor)
        later.clicked.connect(self.close)
        now = QtWidgets.QPushButton("  Restart 3ds Max")
        now.setObjectName("primaryButton")
        now.setIcon(icons.icon("refresh", t["accent_light"] if "accent_light" in t else t["accent"], 16))
        now.setCursor(Qt.PointingHandCursor)
        now.setDefault(True)
        now.clicked.connect(self._restart)
        row.addWidget(later)
        row.addWidget(now)
        lay.addLayout(row)

    def _restart(self):
        from .. import host
        self.hide()
        if not host.restart_max():  # save prompt cancelled: keep the offer open
            self.show()
