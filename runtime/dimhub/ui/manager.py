"""DIM Hub Manager window: header, Discover / Installed / Updates tabs, card grid, footer."""

from .. import host
from ..qt import QtCore, QtGui, QtWidgets, Qt
from ..version import APP_NAME, REPO_URL, RUNTIME_VERSION
from . import icons, theme as themes
from .cards import CARD_MIN_W, PackageCard
from .widgets import FlowLayout, TabButton, clear_layout, CategoryChips

TABS = (("discover", "Discover"), ("installed", "Installed"), ("updates", "Updates"))
SORTS = (("toolbar", "Toolbar order"), ("name", "Name"), ("category", "Category"), ("recent", "Recently installed"))


class EmptyState(QtWidgets.QFrame):
    def __init__(self, t, title, text, button_text, on_click, parent=None):
        super(EmptyState, self).__init__(parent)
        self.setObjectName("emptyState")
        self.setFixedSize(540, 270)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(30, 34, 30, 34)
        lay.setSpacing(10)
        glyph = QtWidgets.QLabel()
        glyph.setPixmap(icons.pixmap("package", t["text_dim"], 48))
        glyph.setAlignment(Qt.AlignCenter)
        lay.addWidget(glyph)
        lay.addSpacing(6)
        for txt, name in ((title, "emptyTitle"), (text, "emptyText")):
            lab = QtWidgets.QLabel(txt)
            lab.setObjectName(name)
            lab.setAlignment(Qt.AlignCenter)
            lab.setWordWrap(True)
            lay.addWidget(lab)
        lay.addSpacing(4)
        btn = QtWidgets.QPushButton(button_text)
        btn.setObjectName("ghostButton")
        btn.setIcon(icons.icon("refresh", t["text"], 16))
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(on_click)
        lay.addWidget(btn, 0, Qt.AlignCenter)


class ManagerWindow(QtWidgets.QDialog):
    def __init__(self, hub, parent=None):
        super(ManagerWindow, self).__init__(parent)
        self.hub = hub
        self.setObjectName("managerWindow")
        self.setWindowTitle(APP_NAME + " Manager")
        self.setWindowFlags(Qt.Window | Qt.WindowCloseButtonHint | Qt.WindowMinMaxButtonsHint)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        s = hub.settings
        self.resize(int(s.get("Manager", "Width")), int(s.get("Manager", "Height")))
        self.setMinimumSize(760, 520)
        self.tab = s.get("Manager", "LastTab") or "installed"
        self._settings_dialog = None
        self._status_text = ""

        self._build()
        self.apply_theme()
        hub.changed.connect(self.refresh_view)
        hub.busy_changed.connect(self._on_busy)
        hub.notify.connect(self._on_notify)
        self._toast_timer = QtCore.QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self._set_status(""))
        self.select_tab(self.tab)

    # ------------------------------------------------------------------ build
    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # header
        header = QtWidgets.QWidget()
        header.setObjectName("header")
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(18, 16, 18, 16)
        hl.setSpacing(12)
        self.logo = QtWidgets.QLabel()
        hl.addWidget(self.logo)
        titles = QtWidgets.QVBoxLayout()
        titles.setSpacing(0)
        t1 = QtWidgets.QLabel("DIM Hub")
        t1.setObjectName("appTitle")
        t2 = QtWidgets.QLabel("Runtime " + RUNTIME_VERSION)
        t2.setObjectName("appSubtitle")
        titles.addStretch(1)
        titles.addWidget(t1)
        titles.addWidget(t2)
        titles.addStretch(1)
        hl.addLayout(titles)
        hl.addStretch(1)
        self.btn_toolbar = QtWidgets.QPushButton("Toolbar Configurator")
        self.btn_updates = QtWidgets.QPushButton("Check Updates")
        for b in (self.btn_toolbar, self.btn_updates):
            b.setObjectName("ghostButton")
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QtCore.QSize(18, 18))
            hl.addWidget(b)
        self.btn_settings = QtWidgets.QPushButton()
        self.btn_settings.setObjectName("iconButton")
        self.btn_settings.setFixedSize(40, 40)
        self.btn_settings.setIconSize(QtCore.QSize(20, 20))
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.setToolTip("Settings")
        hl.addWidget(self.btn_settings)
        root.addWidget(header)
        self.btn_toolbar.clicked.connect(self.open_toolbar_configurator)
        self.btn_updates.clicked.connect(self.check_updates)
        self.btn_settings.clicked.connect(lambda: self.open_settings())

        # tabs
        tabbar = QtWidgets.QWidget()
        tabbar.setObjectName("tabBar")
        tl = QtWidgets.QHBoxLayout(tabbar)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(4)
        self.tab_buttons = {}
        group = QtWidgets.QButtonGroup(self)
        group.setExclusive(True)
        for key, label in TABS:
            b = TabButton(label, themes.get(themes.DEFAULT))
            b.clicked.connect(lambda _=False, k=key: self.select_tab(k))
            group.addButton(b)
            tl.addWidget(b)
            self.tab_buttons[key] = b
        tl.addStretch(1)

        # runtime-update banner: in the tab row, right of the tabs (shown only when needed)
        self.banner = QtWidgets.QFrame()
        self.banner.setObjectName("banner")
        bl = QtWidgets.QHBoxLayout(self.banner)
        bl.setContentsMargins(12, 4, 4, 4)
        bl.setSpacing(10)
        self.banner_text = QtWidgets.QLabel()
        self.banner_text.setObjectName("bannerText")
        bl.addWidget(self.banner_text)
        self.banner_btn = QtWidgets.QPushButton("Update DIM Hub")
        self.banner_btn.setObjectName("primaryButton")
        self.banner_btn.setCursor(Qt.PointingHandCursor)
        self.banner_btn.clicked.connect(lambda: self.hub.update_runtime())
        bl.addWidget(self.banner_btn)
        tl.addWidget(self.banner, 0, Qt.AlignVCenter)
        tl.addSpacing(18)
        root.addWidget(tabbar)

        # filters
        fbar = QtWidgets.QWidget()
        fbar.setObjectName("filterBar")
        fl = QtWidgets.QHBoxLayout(fbar)
        fl.setContentsMargins(18, 10, 18, 10)
        fl.setSpacing(18)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search tools")
        self.search.setClearButtonEnabled(True)
        self.search_action = self.search.addAction(QtGui.QIcon(), QtWidgets.QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh_view)
        fl.addWidget(self.search, 1)
        self.sort = QtWidgets.QComboBox()
        self.sort.setFixedWidth(186)
        for key, label in SORTS:
            self.sort.addItem(label, key)
        idx = max(0, self.sort.findData(self.hub.settings.get("Manager", "Sort")))
        self.sort.setCurrentIndex(idx)
        self.sort.currentIndexChanged.connect(self._on_sort)
        fl.addWidget(self.sort)
        self.btn_update_all = QtWidgets.QPushButton("Update all")
        self.btn_update_all.setObjectName("primaryButton")
        self.btn_update_all.setCursor(Qt.PointingHandCursor)
        self.btn_update_all.clicked.connect(self.update_all)
        fl.addWidget(self.btn_update_all)
        root.addWidget(fbar)

        # category filter buttons
        cbar = QtWidgets.QWidget()
        cbar.setObjectName("categoryBar")
        cl = QtWidgets.QHBoxLayout(cbar)
        cl.setContentsMargins(18, 0, 18, 12)
        self.category = CategoryChips()
        self.category.changed.connect(self.refresh_view)
        cl.addWidget(self.category)
        root.addWidget(cbar)

        # cards
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.host = QtWidgets.QWidget()
        self.host.setObjectName("cardHost")
        self.host_layout = QtWidgets.QVBoxLayout(self.host)
        self.host_layout.setContentsMargins(18, 20, 18, 20)
        self.flow_host = QtWidgets.QWidget()
        self.flow = FlowLayout(self.flow_host, spacing=16, min_item_width=CARD_MIN_W)
        self.flow.setContentsMargins(0, 0, 0, 0)
        self.host_layout.addWidget(self.flow_host)
        self.empty_host = QtWidgets.QWidget()
        self.empty_layout = QtWidgets.QHBoxLayout(self.empty_host)
        self.empty_layout.setContentsMargins(0, 90, 0, 0)
        self.host_layout.addWidget(self.empty_host)
        self.host_layout.addStretch(1)
        self.scroll.setWidget(self.host)
        root.addWidget(self.scroll, 1)

        # footer
        footer = QtWidgets.QWidget()
        footer.setObjectName("footer")
        fo = QtWidgets.QHBoxLayout(footer)
        fo.setContentsMargins(16, 8, 16, 8)
        fo.setSpacing(24)
        self.f_count = QtWidgets.QLabel()
        self.f_updates = QtWidgets.QLabel()
        self.f_status = QtWidgets.QLabel()
        for w in (self.f_count, self.f_updates, self.f_status):
            w.setObjectName("footerText")
            fo.addWidget(w)
        fo.addStretch(1)
        self.f_link = QtWidgets.QLabel()
        self.f_link.setObjectName("footerLink")
        self.f_link.setOpenExternalLinks(True)
        fo.addWidget(self.f_link)
        fo.addStretch(1)
        self.f_runtime = QtWidgets.QLabel("Runtime " + RUNTIME_VERSION)
        self.f_runtime.setObjectName("footerText")
        fo.addWidget(self.f_runtime)
        self.f_online = QtWidgets.QLabel()
        fo.addWidget(self.f_online)
        root.addWidget(footer)

    # ------------------------------------------------------------------ theme
    def apply_theme(self):
        self.t = themes.get(self.hub.settings.get("Themes", "Manager"))
        t = self.t
        self.setStyleSheet(themes.qss(t))
        self.logo.setPixmap(icons.logo_pixmap(t, 46))
        self.btn_toolbar.setIcon(icons.icon("panel", t["text"], 18))
        self.btn_updates.setIcon(icons.icon("refresh", t["text"], 18))
        self.btn_settings.setIcon(icons.icon("settings", t["text"], 20))
        self.btn_update_all.setIcon(icons.icon("update", t["accent_light"], 16))
        self.search_action.setIcon(icons.icon("search", t["text_dim"], 18))
        self.f_link.setText('<a href="{0}" style="color:{1};text-decoration:none">github.com/{2}  ↗</a>'.format(
            REPO_URL, t["accent"], REPO_URL.split("github.com/")[1]))
        for b in self.tab_buttons.values():
            b.theme = t
            b.update()
        self.refresh_view()

    # ------------------------------------------------------------------ state
    def select_tab(self, key):
        leaving_discover = getattr(self, "tab", None) == "discover" and key != "discover"
        if leaving_discover:
            # "New" badges were seen; stop announcing those tools.
            self.hub.mark_known([v["id"] for v in self.hub.discover()])
        self.tab = key
        self.tab_buttons[key].setChecked(True)
        self.hub.settings.set("Manager", "LastTab", key)
        self.refresh_view()

    def _on_sort(self):
        self.hub.settings.set("Manager", "Sort", self.sort.currentData())
        self.refresh_view()

    def _views(self):
        if self.tab == "discover":
            views = self.hub.discover()
        elif self.tab == "updates":
            views = self.hub.updates()
        else:
            views = self.hub.installed()
            key = self.sort.currentData()
            if key == "name":
                views.sort(key=lambda v: v["name"].lower())
            elif key == "category":
                views.sort(key=lambda v: (v["category"].lower(), v["name"].lower()))
            elif key == "recent":
                reg = self.hub.registry
                views.sort(key=lambda v: reg.get(v["id"], {}).get("installed_at", ""), reverse=True)
        return views

    def _filtered(self, views):
        q = self.search.text().strip().lower()
        cat = self.category.currentData()
        out = []
        for v in views:
            if cat and v["category"] != cat:
                continue
            if q and q not in " ".join((v["name"], v["description"], v["category"], v["id"])).lower():
                continue
            out.append(v)
        return out

    def _sync_categories(self):
        counts = {}
        for v in self._views():
            counts[v["category"]] = counts.get(v["category"], 0) + 1
        self.category.set_categories(counts)

    def refresh_view(self):
        if not hasattr(self, "t"):
            return
        self._sync_categories()
        n_disc, n_inst, n_upd = len(self.hub.discover()), len(self.hub.registry), len(self.hub.updates())
        self.tab_buttons["discover"].set_count(n_disc)
        self.tab_buttons["installed"].set_count(n_inst)
        self.tab_buttons["updates"].set_count(n_upd)
        self.sort.setVisible(self.tab == "installed")
        self.btn_update_all.setVisible(self.tab == "updates" and n_upd > 0)
        self.btn_update_all.setEnabled(not self.hub.busy)

        rt_update = self.hub.runtime_update()
        self.banner.setVisible(bool(rt_update) and not self.hub.runtime_staged)
        if rt_update:
            self.banner_text.setText("DIM Hub {} is available".format(rt_update["version"]))
            self.banner_text.setToolTip("You have DIM Hub {}.".format(RUNTIME_VERSION))

        clear_layout(self.flow)
        clear_layout(self.empty_layout)
        views = self._filtered(self._views())
        draggable = False  # toolbar order is the tool number (NN), shared with the DIM Tools toolbar
        full = bool(self.hub.settings.get("General", "FullCards"))
        for v in views:
            card = PackageCard(
                v, self.tab, self.t, busy_label=self.hub.busy.get(v["id"], ""),
                show_desc=full, draggable=draggable, hidden=v["installed"] and self.hub.is_hidden(v["id"]),
                is_new=self.tab == "discover" and self.hub.is_new(v["id"]),
            )
            card.action_requested.connect(self.on_action)
            card.reorder_requested.connect(self.on_reorder)
            self.flow.addWidget(card)
        self.flow_host.setVisible(bool(views))
        self.empty_host.setVisible(not views)
        if not views:
            self.empty_layout.addStretch(1)
            self.empty_layout.addWidget(self._empty_state())
            self.empty_layout.addStretch(1)
        self.flow_host.updateGeometry()

        self.f_count.setText("{} package{}".format(n_inst, "" if n_inst == 1 else "s"))
        self.f_updates.setText("{} update{}".format(n_upd, "" if n_upd == 1 else "s"))
        online = self.hub.online
        self.f_online.setText("Offline" if online is False else "Online" if online else "Not checked")
        self.f_online.setObjectName("offline" if online is not True else "online")
        self.f_online.style().unpolish(self.f_online)
        self.f_online.style().polish(self.f_online)

    def _empty_state(self):
        if self.search.text() or self.category.currentData():
            return EmptyState(self.t, "No packages match", "Try a different search or filter.", "Refresh", self.check_updates)
        if self.tab == "updates":
            return EmptyState(self.t, "Everything is up to date", "All installed tools are on their latest version.", "Check again", self.check_updates)
        if self.tab == "installed":
            return EmptyState(self.t, "No tools installed yet", "Open Discover to install DIM tools.", "Refresh", self.check_updates)
        if self.hub.online is False:
            return EmptyState(self.t, "Catalog unavailable", "DIM Hub could not reach the catalog. Check the connection and try again.", "Retry", self.check_updates)
        return EmptyState(self.t, "Catalog is empty", "No tools have been published yet.", "Refresh", self.check_updates)

    # ------------------------------------------------------------------ actions
    def on_action(self, action, pkg_id):
        hub = self.hub
        view = next((v for v in hub.discover() + hub.installed() if v["id"] == pkg_id), None)
        if action == "run":
            hub.run(pkg_id)
        elif action == "install":
            hub.install(pkg_id)
        elif action == "uninstall":
            name = view["name"] if view else pkg_id
            if QtWidgets.QMessageBox.question(self, "Uninstall", "Remove {} from this 3ds Max?".format(name)) == QtWidgets.QMessageBox.Yes:
                hub.uninstall(pkg_id)
        elif action == "hide":
            hub.set_hidden(pkg_id, True)
        elif action == "show":
            hub.set_hidden(pkg_id, False)
        elif action == "folder":
            from .. import paths
            hub.open_path(paths.package_dir(pkg_id))
        elif action.startswith("manual:") and view:
            hub.open_path(view.get("manuals", {}).get(action.split(":", 1)[1]))
        elif action == "details" and view:
            from .dialogs import DetailsDialog
            DetailsDialog(hub, view, self.t, self).show()

    def on_reorder(self, dragged, target):
        order = self.hub.toolbar_order()
        if dragged in order and target in order:
            order.remove(dragged)
            order.insert(order.index(target), dragged)
            self.hub.set_toolbar_order(order)

    def check_updates(self):
        self.hub.refresh(lambda *_: self.select_tab("updates") if self.hub.updates() else None)

    def update_all(self):
        self.hub.install_many([v["id"] for v in self.hub.updates()])

    def open_settings(self, page=None):
        from .dialogs import SettingsDialog
        dlg = SettingsDialog(self.hub, self)
        if page:
            dlg.select_page(page)
        dlg.theme_changed.connect(self.apply_theme)
        self._settings_dialog = dlg
        dlg.show()
        return dlg

    def open_toolbar_configurator(self):
        from .dialogs import ToolbarDialog
        dlg = ToolbarDialog(self.hub, self.t, self)
        dlg.show()
        return dlg

    # ------------------------------------------------------------------ status
    def _set_status(self, text):
        self._status_text = text
        self.f_status.setText(text)

    def _on_busy(self, text):
        self._set_status(text)
        self.btn_updates.setEnabled(not text)

    def _on_notify(self, level, message):
        self._set_status(message)
        self._toast_timer.start(6000)
        if level == "error":
            QtWidgets.QMessageBox.warning(self, APP_NAME, message)

    def closeEvent(self, event):
        self.hub.settings.set("Manager", "Width", self.width(), save=False)
        self.hub.settings.set("Manager", "Height", self.height())
        super(ManagerWindow, self).closeEvent(event)
