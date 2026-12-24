"""Reusable widgets: toggle switch, tab with count badge, flow layout."""

import html

from .. import categories
from ..qt import QtCore, QtGui, QtWidgets, Qt, Signal


class Switch(QtWidgets.QAbstractButton):
    """iOS-style toggle painted with theme colors."""

    def __init__(self, theme, checked=False, parent=None):
        super(Switch, self).__init__(parent)
        self.theme = theme
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(36, 20)

    def paintEvent(self, _event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        on = self.isChecked()
        track = QtGui.QColor(self.theme["accent"] if on else self.theme["border_strong"])
        if not self.isEnabled():
            track.setAlpha(90)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QtCore.QRectF(0, 0, 36, 20), 10, 10)
        p.setBrush(QtGui.QColor("#ffffff" if on else "#e8e8e8"))
        x = 18 if on else 2
        p.drawEllipse(QtCore.QRectF(x, 2, 16, 16))
        p.end()


class SwitchRow(QtWidgets.QWidget):
    toggled = Signal(bool)

    def __init__(self, theme, text, checked=False, parent=None):
        super(SwitchRow, self).__init__(parent)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.switch = Switch(theme, checked)
        self.label = QtWidgets.QLabel(text)
        self.label.setObjectName("fieldLabel")
        lay.addWidget(self.switch)
        lay.addWidget(self.label)
        lay.addStretch(1)
        self.switch.toggled.connect(self.toggled)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.switch.isEnabled():
            self.switch.toggle()


class TabButton(QtWidgets.QAbstractButton):
    """Tab label + rounded count badge + accent underline when active."""

    def __init__(self, text, theme, parent=None):
        super(TabButton, self).__init__(parent)
        self.setText(text)
        self.theme = theme
        self.count = 0
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("tab")  # font size comes from the stylesheet

    def set_count(self, n):
        self.count = n
        self.updateGeometry()
        self.update()

    def _badge_font(self):
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(11)
        f.setBold(True)
        return f

    def sizeHint(self):
        fm = QtGui.QFontMetrics(self.font())
        bm = QtGui.QFontMetrics(self._badge_font())
        badge_w = max(24, bm.horizontalAdvance(str(self.count)) + 14)
        return QtCore.QSize(22 + fm.horizontalAdvance(self.text()) + 10 + badge_w + 22, 52)

    def paintEvent(self, _event):
        t = self.theme
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        active = self.isChecked()
        hover = self.underMouse()
        fm = QtGui.QFontMetrics(self.font())
        p.setFont(self.font())
        p.setPen(QtGui.QColor(t["text"] if (active or hover) else t["text_dim"]))
        tw = fm.horizontalAdvance(self.text())
        p.drawText(QtCore.QRectF(22, 0, tw + 2, self.height() - 2), Qt.AlignVCenter | Qt.AlignLeft, self.text())

        bf = self._badge_font()
        bm = QtGui.QFontMetrics(bf)
        bw = max(24, bm.horizontalAdvance(str(self.count)) + 14)
        rect = QtCore.QRectF(22 + tw + 10, (self.height() - 20) / 2.0 - 1, bw, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QtGui.QColor(t["accent_fill"] if active else t["badge"]))
        p.drawRoundedRect(rect, 10, 10)
        p.setFont(bf)
        p.setPen(QtGui.QColor(t["accent_light"] if active else t["text_dim"]))
        p.drawText(rect, Qt.AlignCenter, str(self.count))

        if active:
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(t["accent"]))
            p.drawRect(QtCore.QRectF(0, self.height() - 3, self.width(), 3))
        p.end()

    def enterEvent(self, e):
        self.update()
        super(TabButton, self).enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super(TabButton, self).leaveEvent(e)


class FlowLayout(QtWidgets.QLayout):
    """Left-to-right wrapping layout for fixed-width cards."""

    def __init__(self, parent=None, spacing=16, min_item_width=None):
        super(FlowLayout, self).__init__(parent)
        self._items = []
        self._spacing = spacing
        self._min_w = min_item_width  # set -> items stretch to fill each row evenly

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QtCore.QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self._layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())

    def _layout(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        fixed_w = None
        if self._min_w and r.width() > 0:
            cols = max(1, (r.width() + self._spacing) // (self._min_w + self._spacing))
            fixed_w = (r.width() - self._spacing * (cols - 1)) // cols
        for item in self._items:
            hint = item.sizeHint()
            if fixed_w:
                hint = QtCore.QSize(fixed_w, hint.height())
            nx = x + hint.width() + self._spacing
            if nx - self._spacing > r.right() + 1 and line_h > 0:
                x = r.x()
                y += line_h + self._spacing
                nx = x + hint.width() + self._spacing
                line_h = 0
            if not test:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


def category_dot(category, size=10):
    """Small disc in the category's color, or None for any other category."""
    color = categories.COLORS.get(category)
    if not color:
        return None
    pm = QtGui.QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QtGui.QColor(color))
    p.drawEllipse(1, 1, size * 2 - 2, size * 2 - 2)
    p.end()
    return pm


def category_chip(category):
    """The category's name as a chip, with a dot in its color."""
    color = categories.COLORS.get(category)
    text = html.escape(category)
    chip = QtWidgets.QLabel('<span style="color:{}">&#9679;</span> {}'.format(color, text) if color else text)
    chip.setObjectName("chip")
    return chip


class CategoryChips(QtWidgets.QWidget):
    """Row of filter buttons: All, then one per category with its tool count."""
    changed = Signal()

    def __init__(self, parent=None):
        super(CategoryChips, self).__init__(parent)
        self._value = None
        self._buttons = {}
        self._lay = QtWidgets.QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(8)

    def currentData(self):
        return self._value

    def set_categories(self, counts):
        """counts: {category: number of tools in the current tab}."""
        # The studio categories always come first, in this order; any other follows.
        order = categories.CATEGORIES
        extra = sorted(c for c in counts if c not in order)
        names = [None] + list(order) + extra
        if self._value not in names:
            self._value = None
        clear_layout(self._lay)
        self._buttons = {}
        total = sum(counts.values())
        for name in names:
            n = total if name is None else counts.get(name, 0)
            b = QtWidgets.QPushButton("{}{}  {}".format(" " if name in order else "", name or "All", n))   # gap after the dot
            b.setObjectName("filterChip")
            dot = category_dot(name)
            if dot is not None:
                b.setIcon(QtGui.QIcon(dot))
                b.setIconSize(QtCore.QSize(10, 10))
            b.setCheckable(True)
            b.setChecked(name == self._value)
            b.setEnabled(n > 0 or name == self._value)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, v=name: self._pick(v))
            self._lay.addWidget(b)
            self._buttons[name] = b
        self._lay.addStretch(1)

    def _pick(self, value):
        self._value = value
        for name, b in self._buttons.items():
            b.setChecked(name == value)
        self.changed.emit()


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
