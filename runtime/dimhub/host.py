"""Everything that touches 3ds Max lives here, so the rest runs standalone.

Outside Max (preview / tests) every call degrades to a harmless no-op.
pymxs calls must only be made from the main thread.
"""

import os

try:
    from pymxs import runtime as rt
    IN_MAX = True
except ImportError:
    rt = None
    IN_MAX = False


def main_window():
    if not IN_MAX:
        return None
    try:
        import qtmax
        return qtmax.GetQMaxMainWindow()
    except Exception:
        return None


_DIRS = {}


def max_dir(name):
    """getDir #<name> as a str (userScripts, userMacros, userIcons, temp...).

    Cached: pymxs must only be called on 3ds Max's main thread (from a worker
    thread it blocks forever), and background jobs need these paths too.
    warm_dirs() fills the cache on the main thread at startup."""
    if name not in _DIRS:
        _DIRS[name] = str(rt.getDir(rt.Name(name)))
    return _DIRS[name]


def warm_dirs():
    if IN_MAX:
        for name in ("userScripts", "userMacros", "userIcons"):
            max_dir(name)


def max_version_label():
    if not IN_MAX:
        return "standalone preview"
    try:
        major = int(rt.maxVersion()[0])
        # 27000 -> 2025, 26000 -> 2024 ...
        return "3ds Max {}".format(1998 + major // 1000)
    except Exception:
        return "3ds Max"


def prompt(message):
    """Short message in Max's status bar."""
    if IN_MAX:
        try:
            rt.displayTempPrompt(message, 5000)
            return
        except Exception:
            pass
    print("[DIM Hub] " + message)


def file_in(path):
    """Evaluate a MAXScript file (used to register generated macroScripts)."""
    if IN_MAX and os.path.isfile(path):
        rt.fileIn(path)


def message_box(text, title="DIM Hub"):
    if IN_MAX:
        rt.messageBox(text, title=title)
    else:
        print("[{}] {}".format(title, text))
