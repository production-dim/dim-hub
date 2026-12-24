"""Package card used by the Discover / Installed / Updates tabs."""

import os

from ..qt import QAction, QtCore, QtGui, QtWidgets, Qt, Signal
from . import icons
from .widgets import category_chip

CARD_W = 350       # preferred width
CARD_MIN_W = 330   # the grid stretches cards from this width to fill each row
MIME = "application/x-dimhub-package"


def initials(name):
    words = [w for w in name.replace("_", " ").split() if w]
    if len(words) > 1 and words[0].upper() == "DIM":  # "DIM Connect Multi" -> "CM", not "DC"
        words = words[1:]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[1][0]).upper()


def tool_pixmap(view, theme, size):
    path = view.get("icon")
    if path and os.path.isfile(path):
        src = QtGui.QPixmap(path)
        if not src.isNull():
            dpr = 2.0
            px = src.scaled(int(size * dpr), int(size * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            px.setDevicePixelRatio(dpr)
            return px
    return icons.monogram_pixmap(initials(view["name"]), theme, size)


class PackageCard(QtWidgets.QFrame):
    action_requested = Signal(str, str)   # action, pkg_id
    reorder_requested = Signal(str, str)  # dragged_id, target_id

    def __init__(self, view, mode, theme, busy_label="", show_desc=False, draggable=False, hidden=False, is_new=False, parent=None):
        super(PackageCard, self).__init__(parent)
        self.view = view
        self.mode = mode
        self.theme = theme
        self.draggable = draggable
        self._drag_start = None
        self.setObjectName("card")
        self.setAcceptDrops(draggable)
        show_desc = show_desc or mode == "discover"
        self.setFixedHeight(196 if show_desc else 158)
        self.setMinimumWidth(CARD_MIN_W)
        self.resize(CARD_W, self.height())

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # --- top row: icon, title/meta, grip or chip
        top = QtWidgets.QHBoxLayout()
        top.setSpacing(14)
        tile = QtWidgets.QLabel()
        tile.setObjectName("iconTile")
        tile.setFixedSize(54, 54)
        tile.setAlignment(Qt.AlignCenter)
        tile.setPixmap(tool_pixmap(view, theme, 40))
        top.addWidget(tile)

        text = QtWidgets.QVBoxLayout()
        text.setSpacing(2)
        title = QtWidgets.QLabel(view["name"])
        title.setObjectName("cardTitle")
        title.setToolTip(view["name"])
        title.setMinimumWidth(10)
        title.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        meta_txt = "v{} · {}".format(view["version"], view["author"] or "DIM Studio")
        if mode == "updates" and view.get("latest"):
            meta_txt = "v{}  →  v{} · {}".format(view["installed_version"], view["latest"], view["author"] or "DIM Studio")
        meta = QtWidgets.QLabel(meta_txt)
        meta.setObjectName("cardMeta")
        text.addStretch(1)
        text.addWidget(title)
        text.addWidget(meta)
        text.addStretch(1)
        top.addLayout(text, 1)

        if draggable:
            self.grip = QtWidgets.QLabel()
            self.grip.setPixmap(icons.pixmap("grip", theme["text_muted"], 18))
            self.grip.setCursor(Qt.OpenHandCursor)
            self.grip.setToolTip("Drag to change the toolbar order")
            top.addWidget(self.grip, 0, Qt.AlignTop)
        else:
            self.grip = None
        root.addLayout(top)

        if show_desc:
            desc = QtWidgets.QLabel(view["description"] or "No description yet.")
            desc.setObjectName("cardDesc")
            desc.setWordWrap(True)
            desc.setFixedHeight(34)
            desc.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            root.addWidget(desc)

        root.addStretch(1)

        # --- bottom row: primary action, status, more menu
        bottom = QtWidgets.QHBoxLayout()
        bottom.setSpacing(10)
        primary = QtWidgets.QPushButton()
        primary.setObjectName("primaryButton")
        primary.setCursor(Qt.PointingHandCursor)
        primary.setIconSize(QtCore.QSize(16, 16))
        status = None
        if busy_label:
            primary.setText(busy_label + "...")
            primary.setEnabled(False)
        elif mode == "installed":
            primary.setText("Run")
            primary.setIcon(icons.icon("play", theme["accent_light"], 16))
            primary.clicked.connect(lambda: self.action_requested.emit("run", view["id"]))
        elif mode == "updates":
            primary.setText("Update")
            primary.setIcon(icons.icon("update", theme["accent_light"], 16))
            primary.clicked.connect(lambda: self.action_requested.emit("install", view["id"]))
        elif view["installed"] and view["has_update"]:
            primary.setText("Update")
            primary.setIcon(icons.icon("update", theme["accent_light"], 16))
            primary.clicked.connect(lambda: self.action_requested.emit("install", view["id"]))
        elif view["installed"]:
            primary.setText("Run")
            primary.setIcon(icons.icon("play", theme["accent_light"], 16))
            primary.clicked.connect(lambda: self.action_requested.emit("run", view["id"]))
        else:
            primary.setText("Install")
            primary.setIcon(icons.icon("download", theme["accent_light"], 16))
            primary.clicked.connect(lambda: self.action_requested.emit("install", view["id"]))
        bottom.addWidget(primary)
        if status:
            bottom.addWidget(status)
        if hidden and mode == "installed":
            h = QtWidgets.QLabel()
            h.setPixmap(icons.pixmap("eye-off", theme["text_muted"], 16))
            h.setToolTip("Hidden from the DIM Hub toolbar")
            bottom.addWidget(h)
        bottom.addStretch(1)
        if is_new:
            new = QtWidgets.QLabel("New")
            new.setObjectName("chipAccent")
            bottom.addWidget(new, 0, Qt.AlignVCenter)
        elif mode != "updates" and view.get("has_update"):
            up = QtWidgets.QLabel("Update available")
            up.setObjectName("chipAccent")
            bottom.addWidget(up, 0, Qt.AlignVCenter)
        if not draggable and not view.get("has_update"):
            if mode == "discover" and view["installed"]:
                chip = QtWidgets.QLabel("Installed")
                chip.setObjectName("chipAccent")
            else:
                chip = category_chip(view["category"])
            bottom.addWidget(chip, 0, Qt.AlignVCenter)

        more = QtWidgets.QToolButton()
        more.setObjectName("moreButton")
        more.setFixedSize(40, 40)
        more.setIcon(icons.icon("ellipsis", theme["text"], 18))
        more.setIconSize(QtCore.QSize(18, 18))
        more.setCursor(Qt.PointingHandCursor)
        more.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        more.setMenu(self._build_menu(hidden))
        bottom.addWidget(more)
        root.addLayout(bottom)

    # ------------------------------------------------------------------ menu
    def _act(self, menu, text, icon_name, action, color=None):
        a = QAction(icons.icon(icon_name, color or self.theme["text_dim"], 16), text, menu)
        a.triggered.connect(lambda: self.action_requested.emit(action, self.view["id"]))
        menu.addAction(a)
        return a

    def _build_menu(self, hidden):
        v = self.view
        m = QtWidgets.QMenu(self)
        self._act(m, "Details", "info", "details")
        if v["installed"]:
            for lang in sorted(v.get("manuals", {})):
                self._act(m, "Open manual ({})".format(lang.upper()), "book", "manual:" + lang)
            self._act(m, "Open folder", "folder", "folder")
            if v.get("kind") == "installer":
                pass  # the tool owns its button on the DIM Tools toolbar
            elif hidden:
                self._act(m, "Show on toolbar", "eye", "show")
            else:
                self._act(m, "Hide from toolbar", "eye-off", "hide")
            if v.get("remote"):
                self._act(m, "Reinstall", "refresh", "install")
            if not v.get("required"):
                m.addSeparator()
                self._act(m, "Uninstall", "trash", "uninstall", self.theme["danger"])
        else:
            self._act(m, "Install", "download", "install")
        return m

    # ------------------------------------------------------------------ drag & drop reorder
    def mousePressEvent(self, event):
        if self.draggable and event.button() == Qt.LeftButton:
            self._drag_start = event.position().toPoint() if hasattr(event, "position") else event.pos()
        super(PackageCard, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (self.draggable and self._drag_start is not None and event.buttons() & Qt.LeftButton):
            return
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if (pos - self._drag_start).manhattanLength() < QtWidgets.QApplication.startDragDistance():
            return
        drag = QtGui.QDrag(self)
        mime = QtCore.QMimeData()
        mime.setData(MIME, self.view["id"].encode("utf-8"))
        drag.setMimeData(mime)
        drag.setPixmap(self.grab().scaledToWidth(220, Qt.SmoothTransformation))
        self._drag_start = None
        drag.exec(Qt.MoveAction) if hasattr(drag, "exec") else drag.exec_(Qt.MoveAction)

    def _set_target(self, on):
        self.setProperty("dropTarget", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME):
            self._set_target(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, _event):
        self._set_target(False)

    def dropEvent(self, event):
        self._set_target(False)
        dragged = bytes(event.mimeData().data(MIME)).decode("utf-8")
        if dragged and dragged != self.view["id"]:
            self.reorder_requested.emit(dragged, self.view["id"])
        event.acceptProposedAction()
