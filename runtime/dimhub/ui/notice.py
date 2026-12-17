"""Update notification: a small panel in the bottom-right corner of 3ds Max
listing updated tools, new tools and a DIM Hub update, with
Update all / Open DIM Hub / Later. It stays until the user picks one."""

from ..qt import QtCore, QtGui, QtWidgets, Qt, Signal
from ..version import RUNTIME_VERSION
from . import icons, theme as themes
from .cards import tool_pixmap

MAX_ROWS = 6


class UpdateNotice(QtWidgets.QFrame):
    update_all = Signal()
    open_hub = Signal()

    def __init__(self, t, updates, new_tools, runtime_info, parent=None):
        super(UpdateNotice, self).__init__(parent)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setObjectName("noticeFrame")
        self.setStyleSheet(themes.qss(t) + """
QFrame#noticeFrame {{ background: {panel}; border: 1px solid {accent}; border-radius: 12px; }}
QLabel#noticeTitle {{ font-size: 15px; font-weight: 700; background: transparent; }}
QLabel#rowName {{ font-size: 13px; background: transparent; }}
QLabel#rowMeta {{ font-size: 12px; color: {text_dim}; background: transparent; }}
""".format(**t))
        self.setFixedWidth(400)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 12, 14)
        lay.setSpacing(10)

        head = QtWidgets.QHBoxLayout()
        logo = QtWidgets.QLabel()
        logo.setPixmap(icons.logo_pixmap(t, 30))
        head.addWidget(logo)
        parts = []
        if updates:
            parts.append("{} update{}".format(len(updates), "" if len(updates) == 1 else "s"))
        if new_tools:
            parts.append("{} new tool{}".format(len(new_tools), "" if len(new_tools) == 1 else "s"))
        if runtime_info:
            parts.append("DIM Hub update")
        title = QtWidgets.QLabel("DIM Hub: " + ", ".join(parts))
        title.setObjectName("noticeTitle")
        head.addWidget(title, 1)
        close = QtWidgets.QPushButton()
        close.setObjectName("closeButton")
        close.setFixedSize(26, 26)
        close.setIcon(icons.icon("x", t["text_dim"], 14))
        close.setToolTip("Later")
        close.clicked.connect(self.close)
        head.addWidget(close)
        lay.addLayout(head)

        rows = []
        if runtime_info:
            rows.append((icons.logo_pixmap(t, 28), "DIM Hub", "v{}  →  v{}".format(RUNTIME_VERSION, runtime_info["version"])))
        for v in updates:
            rows.append((tool_pixmap(v, t, 28), v["name"], "v{}  →  v{}".format(v["installed_version"], v["latest"])))
        for v in new_tools:
            rows.append((tool_pixmap(v, t, 28), v["name"], "New tool · v{}".format(v["latest"])))
        for px, name, meta in rows[:MAX_ROWS]:
            r = QtWidgets.QHBoxLayout()
            r.setSpacing(10)
            ic = QtWidgets.QLabel()
            ic.setPixmap(px)
            r.addWidget(ic)
            n = QtWidgets.QLabel(name)
            n.setObjectName("rowName")
            r.addWidget(n, 1)
            m = QtWidgets.QLabel(meta)
            m.setObjectName("rowMeta")
            r.addWidget(m)
            lay.addLayout(r)
        if len(rows) > MAX_ROWS:
            more = QtWidgets.QLabel("and {} more...".format(len(rows) - MAX_ROWS))
            more.setObjectName("rowMeta")
            lay.addWidget(more)

        btns = QtWidgets.QHBoxLayout()
        btns.setSpacing(8)
        if updates:
            b = QtWidgets.QPushButton("Update all")
            b.setObjectName("primaryButton")
            b.setIcon(icons.icon("update", t["accent_light"], 16))
            b.clicked.connect(lambda: (self.update_all.emit(), self.close()))
            btns.addWidget(b)
        o = QtWidgets.QPushButton("Open DIM Hub")
        o.setObjectName("ghostButton" if updates else "primaryButton")
        o.clicked.connect(lambda: (self.open_hub.emit(), self.close()))
        btns.addWidget(o)
        btns.addStretch(1)
        later = QtWidgets.QPushButton("Later")
        later.setObjectName("ghostButton")
        later.clicked.connect(self.close)
        btns.addWidget(later)
        lay.addSpacing(4)
        lay.addLayout(btns)

    def show_in_corner(self, anchor=None):
        self.adjustSize()
        if anchor is not None:
            geo = anchor.frameGeometry()
        else:
            screen = QtGui.QGuiApplication.primaryScreen()
            geo = screen.availableGeometry()
        self.move(geo.right() - self.width() - 24, geo.bottom() - self.height() - 60)
        self.show()
        self.raise_()
