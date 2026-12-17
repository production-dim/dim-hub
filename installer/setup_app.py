"""DIM_Hub_Setup.exe - installs DIM Hub into every 3ds Max version on this PC
without opening 3ds Max.

    DIM_Hub_Setup.exe              window: pick versions, Install / Uninstall
    DIM_Hub_Setup.exe /silent      install into all detected versions, no window
    DIM_Hub_Setup.exe /uninstall   remove from all detected versions, no window

Exit codes (silent): 0 ok, 1 no 3ds Max user folder found, 2 error.

What it writes per 3ds Max version (<user> = %LOCALAPPDATA%/Autodesk/3dsMax/<ver>/<LANG>):
    <user>/scripts/DIM_Hub/runtime/dimhub/...     the runtime (replaced on reinstall)
    <user>/scripts/startup/dimhub_startup.ms      loads DIM Hub when 3ds Max starts
    <user>/scripts/DIM_Hub/data/first_run         Manager opens on Discover at next start
Installed tools and settings in DIM_Hub/packages and DIM_Hub/data are kept on reinstall.
"""

import glob
import os
import re
import shutil
import subprocess
import sys

APP = "DIM Hub"


def payload_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "payload") if hasattr(sys, "_MEIPASS") else base


def payload_runtime():
    return os.path.join(payload_dir(), "runtime", "dimhub")


def payload_startup():
    p = payload_dir()
    return os.path.join(p, "dimhub_startup.ms") if hasattr(sys, "_MEIPASS") else os.path.join(p, "installer", "dimhub_startup.ms")


def payload_version():
    with open(os.path.join(payload_runtime(), "version.py"), "r", encoding="utf-8") as fh:
        return re.search(r'RUNTIME_VERSION = "([^"]+)"', fh.read()).group(1)


# ---------------------------------------------------------------- detection
class MaxTarget(object):
    def __init__(self, user_dir):
        self.user_dir = user_dir                       # .../3dsMax/2025 - 64bit/ENU
        ver_folder = os.path.basename(os.path.dirname(user_dir))
        self.year = ver_folder.split(" ")[0]
        self.lang = os.path.basename(user_dir)
        self.label = "3ds Max {} ({})".format(self.year, self.lang)
        self.scripts = os.path.join(user_dir, "scripts")
        self.hub = os.path.join(self.scripts, "DIM_Hub")
        self.runtime = os.path.join(self.hub, "runtime")
        self.startup = os.path.join(self.scripts, "startup", "dimhub_startup.ms")
        self.usermacros = os.path.join(user_dir, "usermacros")

    def installed_version(self):
        vf = os.path.join(self.runtime, "dimhub", "version.py")
        if not os.path.isfile(vf):
            return None
        try:
            with open(vf, "r", encoding="utf-8") as fh:
                return re.search(r'RUNTIME_VERSION = "([^"]+)"', fh.read()).group(1)
        except Exception:
            return "?"


def detect():
    root = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Autodesk", "3dsMax")
    found = []
    for d in sorted(glob.glob(os.path.join(root, "* - 64bit", "*"))):
        if os.path.isdir(d) and re.match(r"^\d{4} - 64bit$", os.path.basename(os.path.dirname(d))) \
                and (os.path.isdir(os.path.join(d, "scripts")) or os.path.isdir(os.path.join(d, "usermacros"))):
            found.append(MaxTarget(d))
    return found


def max_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq 3dsmax.exe", "/NH"], capture_output=True, text=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "3dsmax.exe" in out.lower()
    except Exception:
        return False


# ---------------------------------------------------------------- actions
def install(target, log):
    old = target.installed_version()
    os.makedirs(target.hub, exist_ok=True)
    shutil.rmtree(target.runtime, ignore_errors=True)
    shutil.copytree(payload_runtime(), os.path.join(target.runtime, "dimhub"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    os.makedirs(os.path.dirname(target.startup), exist_ok=True)
    shutil.copyfile(payload_startup(), target.startup)
    data = os.path.join(target.hub, "data")
    os.makedirs(data, exist_ok=True)
    with open(os.path.join(data, "first_run"), "w") as fh:
        fh.write("installed by DIM_Hub_Setup.exe\n")
    new = target.installed_version()
    log("{}: {} {}".format(target.label, "updated {} -> {}".format(old, new) if old else "installed", "" if old else new))


def uninstall(target, log):
    for mcr in glob.glob(os.path.join(target.usermacros, "DIMHub_*.mcr")):
        try:
            os.remove(mcr)
        except OSError:
            pass
    if os.path.isfile(target.startup):
        os.remove(target.startup)
    shutil.rmtree(target.hub, ignore_errors=True)
    log("{}: removed".format(target.label))


# ---------------------------------------------------------------- silent mode
def run_silent(mode):
    targets = detect()
    if not targets:
        print("No 3ds Max user folder found. Start 3ds Max once, then run setup again.")
        return 1
    try:
        for t in targets:
            (uninstall if mode == "uninstall" else install)(t, print)
    except Exception as exc:  # noqa: BLE001
        print("Error: {}".format(exc))
        return 2
    return 0


# ---------------------------------------------------------------- window
def run_gui():
    import tkinter as tk
    from tkinter import messagebox

    C = {"bg": "#141414", "panel": "#1a1a1a", "border": "#333333", "text": "#e6e6e6", "dim": "#9a9a9a",
         "accent": "#f2a93c", "accent_light": "#ffbe55", "fill": "#241b0d", "danger": "#ef6a5f"}
    version = payload_version()

    try:  # crisp text on scaled displays (125%, 150%) instead of a stretched bitmap
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    root.title("{} Setup {}".format(APP, version))
    root.configure(bg=C["bg"])
    root.resizable(False, False)
    try:
        root.iconbitmap(os.path.join(payload_dir(), "dimhub.ico"))
    except Exception:
        pass
    font = ("Segoe UI", 10)

    head = tk.Frame(root, bg=C["bg"])
    head.pack(fill="x", padx=24, pady=(20, 6))
    tk.Label(head, text="DIM Hub", font=("Segoe UI", 20, "bold"), fg=C["text"], bg=C["bg"]).pack(anchor="w")
    tk.Label(head, text="Setup  ·  Runtime " + version, font=("Segoe UI", 10), fg=C["accent"], bg=C["bg"]).pack(anchor="w")
    tk.Label(root, text="Installs DIM Hub into the 3ds Max versions below. Your tools, settings and scenes are kept.",
             font=font, fg=C["dim"], bg=C["bg"], wraplength=460, justify="left").pack(anchor="w", padx=24, pady=(4, 12))

    box = tk.Frame(root, bg=C["panel"], highlightbackground=C["border"], highlightthickness=1)
    box.pack(fill="x", padx=24)
    targets = detect()
    checks = []
    if not targets:
        tk.Label(box, text="No 3ds Max user folder found.\nStart 3ds Max once, close it, then run this setup again.",
                 font=font, fg=C["accent_light"], bg=C["panel"], justify="left").pack(anchor="w", padx=14, pady=14)
    for t in targets:
        var = tk.BooleanVar(value=True)
        cur = t.installed_version()
        status = "installed {}".format(cur) if cur else "not installed"
        row = tk.Frame(box, bg=C["panel"])
        row.pack(fill="x", padx=12, pady=6)
        tk.Checkbutton(row, text=t.label, variable=var, font=("Segoe UI", 11), fg=C["text"], bg=C["panel"],
                       activebackground=C["panel"], activeforeground=C["accent_light"], selectcolor=C["fill"],
                       highlightthickness=0, bd=0).pack(side="left")
        state = tk.Label(row, text=status, font=("Segoe UI", 9), fg=C["dim"], bg=C["panel"])
        state.pack(side="right")
        checks.append((t, var, state))

    def refresh_states():
        for t, _v, lab in checks:
            cur = t.installed_version()
            lab.config(text="installed {}".format(cur) if cur else "not installed",
                       fg=C["accent_light"] if cur else C["dim"])

    # Buttons are packed at the bottom FIRST, so a longer status text can never push them out.
    bar = tk.Frame(root, bg=C["bg"])
    bar.pack(side="bottom", fill="x", padx=24, pady=20)

    status = tk.Label(root, text="", font=font, fg=C["accent_light"], bg=C["bg"], wraplength=470, justify="left", anchor="nw")
    status.pack(fill="x", anchor="w", padx=24, pady=(12, 0))
    if max_running():
        status.config(text="3ds Max is open. You can install now; DIM Hub starts the next time you open 3ds Max.")

    lines = []

    def log(msg):
        lines.append(msg)
        status.config(text="\n".join(lines))
        root.update_idletasks()

    def chosen():
        return [t for t, v, _lab in checks if v.get()]

    def do_install():
        sel = chosen()
        if not sel:
            return
        del lines[:]
        try:
            for t in sel:
                install(t, log)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror(APP, "Installation failed:\n{}".format(exc))
            return
        finally:
            refresh_states()
        log("Done. Start 3ds Max: the DIM Hub Manager opens and you can install tools from Discover.")
        set_button(btn_install, "Close", root.destroy)

    def do_uninstall():
        sel = [t for t in chosen() if t.installed_version() or os.path.isfile(t.startup)]
        if not sel:
            messagebox.showinfo(APP, "DIM Hub is not installed in the selected versions.")
            return
        if not messagebox.askyesno(APP, "Remove DIM Hub and the tools it installed from:\n\n{}\n\nScenes and tool settings are kept.".format(
                "\n".join(t.label for t in sel))):
            return
        del lines[:]
        for t in sel:
            uninstall(t, log)
        refresh_states()

    def button(parent, text, cmd, fg, border, fill):
        b = tk.Label(parent, text=text, font=("Segoe UI", 11, "bold"), fg=fg, bg=fill, padx=20, pady=7, cursor="hand2",
                     highlightbackground=border, highlightthickness=1)
        b.cmd = cmd
        b.bind("<Button-1>", lambda _e: b.cmd())
        return b

    def set_button(b, text, cmd):
        b.configure(text=text)
        b.cmd = cmd

    btn_install = button(bar, "Install", do_install, C["accent_light"], C["accent"], C["fill"])
    btn_install.pack(side="right")
    if targets:
        button(bar, "Uninstall", do_uninstall, C["danger"], C["border"], C["bg"]).pack(side="left")
    else:
        set_button(btn_install, "Close", root.destroy)

    # Position only (no fixed size), so the window grows with the status text.
    root.minsize(520, 0)
    root.update_idletasks()
    w, h = max(520, root.winfo_reqwidth()), root.winfo_reqheight()
    root.geometry("+{}+{}".format((root.winfo_screenwidth() - w) // 2, (root.winfo_screenheight() - h) // 3))
    if os.environ.get("DIMHUB_SETUP_SELFTEST") == "install" and targets:
        # Build-time window test: install, then report whether the buttons fit, and close.
        def report():
            root.update_idletasks()
            report_path = os.environ.get("DIMHUB_SETUP_REPORT")
            if report_path:
                with open(report_path, "w") as fh:
                    fh.write("window_h={} bar_bottom={} buttons={} status={!r} rows={}\n".format(
                        root.winfo_height(), bar.winfo_y() + bar.winfo_height(),
                        [c.cget("text") for c in bar.winfo_children()], status.cget("text"),
                        [lab.cget("text") for _t, _v, lab in checks]))
            root.destroy()

        root.after(800, do_install)
        root.after(2500, report)
    root.mainloop()
    return 0


def main(argv):
    flags = {a.lower().lstrip("/-") for a in argv[1:]}
    if "silent" in flags or "s" in flags:
        return run_silent("install")
    if "uninstall" in flags:
        return run_silent("uninstall")
    return run_gui()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
