"""Qt binding shim: PySide6 first (3ds Max 2025+), PySide2 fallback."""

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtGui import QAction
    PYSIDE = 6
except ImportError:  # pragma: no cover - older Max
    from PySide2 import QtCore, QtGui, QtWidgets
    from PySide2.QtWidgets import QAction
    PYSIDE = 2

Qt = QtCore.Qt
Signal = QtCore.Signal
Slot = QtCore.Slot


def exec_(obj, *args):
    """Call exec() or exec_() depending on binding."""
    fn = getattr(obj, "exec", None) or getattr(obj, "exec_")
    return fn(*args)
