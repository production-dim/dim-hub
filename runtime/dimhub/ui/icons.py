"""Line icons drawn with QPainter on a 24x24 grid - no image assets to ship.

icon(name, color, size)       -> QIcon
pixmap(name, color, size)     -> QPixmap
icon_file(name, color, size)  -> PNG path (for QSS url())
"""

import math
import os

from .. import paths
from ..qt import QtCore, QtGui, Qt

_cache = {}

P = QtCore.QPointF


def _poly(p, *pts, closed=False):
    path = QtGui.QPainterPath(P(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(P(*pt))
    if closed:
        path.closeSubpath()
    p.drawPath(path)


def _dot(p, x, y, r=1.6):
    p.save()
    p.setBrush(p.pen().color())
    p.setPen(Qt.NoPen)
    p.drawEllipse(P(x, y), r, r)
    p.restore()


def _arrow_arc(p, start, span, head_dir):
    rect = QtCore.QRectF(4, 4, 16, 16)
    path = QtGui.QPainterPath()
    path.arcMoveTo(rect, start)
    path.arcTo(rect, start, span)
    p.drawPath(path)
    end = start + span
    x = 12 + 8 * math.cos(math.radians(end))
    y = 12 - 8 * math.sin(math.radians(end))
    dx, dy = head_dir
    _poly(p, (x + dx * 3.5 - dy * 3.5, y + dy * 3.5 + dx * 3.5), (x, y), (x - dx * 3.5 - dy * 3.5, y - dy * 3.5 + dx * 3.5))


def _draw(name, p):
    if name == "search":
        p.drawEllipse(P(10.5, 10.5), 6.5, 6.5)
        _poly(p, (15.5, 15.5), (20.5, 20.5))
    elif name == "settings":
        p.drawEllipse(P(12, 12), 3, 3)
        p.drawEllipse(P(12, 12), 7, 7)
        for i in range(8):
            a = math.radians(i * 45)
            _poly(p, (12 + 7 * math.cos(a), 12 + 7 * math.sin(a)), (12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a)))
    elif name == "refresh":
        _arrow_arc(p, 20, 150, (0, -1))
        _arrow_arc(p, 200, 150, (0, 1))
    elif name == "play":
        _poly(p, (8, 5), (19, 12), (8, 19), closed=True)
    elif name == "ellipsis":
        for x in (6, 12, 18):
            _dot(p, x, 12, 1.7)
    elif name == "package":
        _poly(p, (12, 2.5), (20.5, 7), (20.5, 17), (12, 21.5), (3.5, 17), (3.5, 7), closed=True)
        _poly(p, (3.5, 7), (12, 11.5), (20.5, 7))
        _poly(p, (12, 11.5), (12, 21.5))
        _poly(p, (7.8, 4.8), (16.2, 9.2))
    elif name == "hub":
        _poly(p, (12, 2.5), (20.5, 7), (20.5, 17), (12, 21.5), (3.5, 17), (3.5, 7), closed=True)
        _poly(p, (3.5, 7), (12, 11.5), (20.5, 7))
        _poly(p, (12, 11.5), (12, 21.5))
        p.save()
        p.setBrush(p.pen().color())
        p.drawEllipse(P(17.5, 17.5), 3.2, 3.2)
        p.restore()
    elif name == "panel":
        p.drawRoundedRect(QtCore.QRectF(3.5, 4, 17, 16), 2.5, 2.5)
        _poly(p, (3.5, 9.5), (20.5, 9.5))
    elif name == "grip":
        for x in (9, 15):
            for y in (6, 12, 18):
                _dot(p, x, y, 1.5)
    elif name == "chevron-down":
        _poly(p, (6, 9), (12, 15), (18, 9))
    elif name == "chevron-up":
        _poly(p, (6, 15), (12, 9), (18, 15))
    elif name == "external":
        _poly(p, (18, 13.5), (18, 20), (4, 20), (4, 6), (10.5, 6))
        _poly(p, (10, 14), (20, 4))
        _poly(p, (14, 4), (20, 4), (20, 10))
    elif name == "trash":
        _poly(p, (3.5, 6.5), (20.5, 6.5))
        _poly(p, (9, 6.5), (9, 3.5), (15, 3.5), (15, 6.5))
        _poly(p, (5.5, 6.5), (6.5, 20.5), (17.5, 20.5), (18.5, 6.5))
        _poly(p, (10, 10.5), (10, 16.5))
        _poly(p, (14, 10.5), (14, 16.5))
    elif name == "download":
        _poly(p, (12, 3.5), (12, 15))
        _poly(p, (7, 10), (12, 15), (17, 10))
        _poly(p, (4, 20), (20, 20))
    elif name == "update":
        p.drawEllipse(P(12, 12), 9, 9)
        _poly(p, (12, 16.5), (12, 7.5))
        _poly(p, (8, 11), (12, 7), (16, 11))
    elif name == "check":
        _poly(p, (5, 12.5), (10, 17.5), (19.5, 7))
    elif name == "circle-check":
        p.drawEllipse(P(12, 12), 9, 9)
        _poly(p, (8, 12.5), (11, 15.5), (16.5, 9.5))
    elif name == "x":
        _poly(p, (6, 6), (18, 18))
        _poly(p, (18, 6), (6, 18))
    elif name == "info":
        p.drawEllipse(P(12, 12), 9, 9)
        _poly(p, (12, 11), (12, 16.5))
        _dot(p, 12, 7.8, 1.3)
    elif name == "folder":
        _poly(p, (3, 6), (9.5, 6), (11.5, 8.5), (21, 8.5), (21, 19), (3, 19), closed=True)
    elif name == "book":
        _poly(p, (12, 7), (9, 5), (3, 5), (3, 18), (9, 18), (12, 20), closed=False)
        _poly(p, (12, 7), (15, 5), (21, 5), (21, 18), (15, 18), (12, 20))
        _poly(p, (12, 7), (12, 20))
    elif name == "eye-off":
        _poly(p, (4, 4), (20, 20))
        path = QtGui.QPainterPath(P(2.5, 12))
        path.quadTo(P(12, 2), P(21.5, 12))
        path.quadTo(P(12, 22), P(2.5, 12))
        p.drawPath(path)
    elif name == "eye":
        path = QtGui.QPainterPath(P(2.5, 12))
        path.quadTo(P(12, 2), P(21.5, 12))
        path.quadTo(P(12, 22), P(2.5, 12))
        p.drawPath(path)
        p.drawEllipse(P(12, 12), 3, 3)
    elif name == "copy":
        p.drawRoundedRect(QtCore.QRectF(8.5, 8.5, 12, 12), 2, 2)
        _poly(p, (5.5, 15.5), (3.5, 15.5), (3.5, 3.5), (15.5, 3.5), (15.5, 5.5))
    elif name == "cloud-off":
        _poly(p, (3, 3), (21, 21))
        path = QtGui.QPainterPath(P(7, 18))
        path.cubicTo(P(1, 18), P(2, 10), P(7.5, 10.5))
        path.cubicTo(P(9, 5), P(17, 5), P(17.5, 10.5))
        path.cubicTo(P(22.5, 10.5), P(22.5, 18), P(17, 18))
        path.closeSubpath()
        p.drawPath(path)
    elif name == "sliders":
        for y, x in ((6, 15), (12, 8), (18, 13)):
            _poly(p, (3.5, y), (20.5, y))
            p.save()
            p.setBrush(p.pen().color())
            p.drawEllipse(P(x, y), 2.2, 2.2)
            p.restore()
    else:
        p.drawRect(QtCore.QRectF(4, 4, 16, 16))


def pixmap(name, color="#c8c8c8", size=18, stroke=2.0, dpr=2.0):
    key = (name, color, size, stroke, dpr)
    if key in _cache:
        return _cache[key]
    px = QtGui.QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.transparent)
    p = QtGui.QPainter(px)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.scale(size * dpr / 24.0, size * dpr / 24.0)
    pen = QtGui.QPen(QtGui.QColor(color), stroke)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    _draw(name, p)
    p.end()
    px.setDevicePixelRatio(dpr)
    _cache[key] = px
    return px


def icon(name, color="#c8c8c8", size=18):
    return QtGui.QIcon(pixmap(name, color, size))


def icon_file(name, color, size=14):
    folder = paths.cache_dir("glyphs")
    path = os.path.join(folder, "{}_{}_{}.png".format(name, color.strip("#"), size))
    if not os.path.isfile(path):
        pixmap(name, color, size, dpr=1.0).save(path, "PNG")
    return paths.fwd(path)


def logo_pixmap(theme, size=46):
    """Rounded tile with the hub glyph - the app mark used in header, toolbar, macro."""
    dpr = 2.0
    px = QtGui.QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.transparent)
    p = QtGui.QPainter(px)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.scale(dpr, dpr)
    rect = QtCore.QRectF(1, 1, size - 2, size - 2)
    p.setPen(QtGui.QPen(QtGui.QColor(theme["accent"]), 1.5))
    p.setBrush(QtGui.QColor(theme["accent_fill"]))
    p.drawRoundedRect(rect, size * 0.22, size * 0.22)
    glyph = pixmap("hub", theme["accent_light"], int(size * 0.58))
    off = (size - size * 0.58) / 2.0
    p.drawPixmap(QtCore.QPointF(off, off), glyph)
    p.end()
    px.setDevicePixelRatio(dpr)
    return px


def monogram_pixmap(text, theme, size=52):
    """Fallback tool icon: initials on an accent tile."""
    dpr = 2.0
    px = QtGui.QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.transparent)
    p = QtGui.QPainter(px)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.scale(dpr, dpr)
    p.setPen(Qt.NoPen)
    p.setBrush(QtGui.QColor(theme["accent_fill"]))
    p.drawRoundedRect(QtCore.QRectF(0, 0, size, size), 10, 10)
    font = QtGui.QFont("Segoe UI", int(size * 0.3))
    font.setBold(True)
    p.setFont(font)
    p.setPen(QtGui.QColor(theme["accent_light"]))
    p.drawText(QtCore.QRectF(0, 0, size, size), Qt.AlignCenter, text)
    p.end()
    px.setDevicePixelRatio(dpr)
    return px
