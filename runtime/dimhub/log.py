"""Small file logger (logs/dimhub.log, rotated at ~512 KB)."""

import datetime
import os
import traceback

from . import paths

_debug = False


def set_debug(enabled):
    global _debug
    _debug = bool(enabled)


def _write(level, message):
    path = os.path.join(paths.logs_dir(), "dimhub.log")
    try:
        if os.path.isfile(path) and os.path.getsize(path) > 512 * 1024:
            os.replace(path, path + ".1")
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("{} [{}] {}\n".format(stamp, level, message))
    except Exception:
        pass


def info(message):
    _write("INFO", message)


def warn(message):
    _write("WARN", message)


def debug(message):
    if _debug:
        _write("DEBUG", message)


def error(message, exc=True):
    if exc:
        message = message + "\n" + traceback.format_exc()
    _write("ERROR", message)
