"""Everything that touches 3ds Max lives here, so the rest runs standalone.

Outside Max (preview / tests) every call degrades to a harmless no-op.
pymxs calls must only be made from the main thread.
"""

import os
import sys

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


def restart_command(exe, pid, scene=""):
    """PowerShell (hidden) that waits for this 3ds Max to exit, then starts it again,
    reopening the scene. Encoded so paths with spaces/quotes need no escaping."""
    import base64
    q = lambda s: "'" + s.replace("'", "''") + "'"
    script = "Wait-Process -Id {} -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2; ".format(int(pid))
    script += "Start-Process -FilePath {}".format(q(exe))
    if scene:
        script += " -ArgumentList {}".format(q('"' + scene + '"'))
    return ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden",
            "-EncodedCommand", base64.b64encode(script.encode("utf-16-le")).decode("ascii")]


def restart_max():
    """Ask to save the scene, close 3ds Max and start it again. Returns False if
    the user cancelled the save prompt (nothing happens then)."""
    import subprocess
    if not IN_MAX:
        print("[DIM Hub] restart_max: preview mode, 3ds Max would restart now")
        return True
    if not rt.checkForSave():
        return False
    scene = str(rt.maxFilePath) + str(rt.maxFileName) if str(rt.maxFileName) else ""
    exe = os.path.join(max_dir("maxroot"), "3dsmax.exe")
    if not os.path.isfile(exe):
        exe = sys.executable
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(restart_command(exe, os.getpid(), scene), creationflags=flags, close_fds=True)
    rt.quitMax(rt.Name("noPrompt"))
    return True


def message_box(text, title="DIM Hub"):
    if IN_MAX:
        rt.messageBox(text, title=title)
    else:
        print("[{}] {}".format(title, text))
