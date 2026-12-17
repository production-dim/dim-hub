# DIM Hub

DIM Hub is the home of the DIM Studio tools for Autodesk 3ds Max. Install every DIM tool from one
window, run them from one toolbar, and get a notification whenever a tool is updated or a new one
is added.

## Download

**[⬇ Download DIM_Hub_Installer.mzp](https://github.com/production-dim/dim-hub/releases/download/catalog/DIM_Hub_Installer.mzp)**

This link always points to the latest version.

---

## Installation

**Requirements:** Autodesk 3ds Max 2022 or newer on Windows (tested on 3ds Max 2025), and an
internet connection to install and update tools.

1. **Save your work.** Installing does not touch your scenes, but it's good practice.
2. **Download** `DIM_Hub_Installer.mzp` with the link above.
3. **Drag** the `.mzp` file from your Downloads folder into any 3ds Max **viewport**.
4. When it finishes:
   - The status bar at the bottom shows *DIM Hub installed*.
   - The **DIM Hub Manager** window opens on the **Discover** tab.
   - The **DIM Hub toolbar** appears at the top of 3ds Max.
5. In **Discover**, click **Install** on each tool you want. Each tool gets a **Run** button and a
   button on the DIM Hub toolbar.

That's it. DIM Hub now loads by itself every time 3ds Max starts.

> If dragging the file does nothing, use **Scripting > Run Script...**, set the file type to
> *All files (\*.\*)*, and open `DIM_Hub_Installer.mzp`.

### Opening DIM Hub later

Use any of these:

- Click the **DIM Hub** button on the DIM Hub toolbar.
- Press **X** in 3ds Max and search for **DIM Hub**.
- **Customize > Customize User Interface > Toolbars**, category **DIM Hub**: drag *DIM Hub* or any
  tool onto your own toolbars, menus or hotkeys.

---

## Updates

DIM Hub checks for changes **every time 3ds Max starts** and **every hour** while it is open.
When something is new, a notification appears in the bottom-right corner:

- **Update all**: updates your installed tools (and DIM Hub itself, if it has an update).
- **Open DIM Hub**: shows the details. New tools are marked **New** in Discover.
- **Later**: hides the notification. You'll be reminded at the next 3ds Max start.

The **DIM Hub** toolbar button turns orange and shows how many updates are waiting, for example
`DIM Hub (3)`. You can also click **Check Updates** in the Manager at any time.

Nothing installs without your click. To change how often it checks, or to let updates install
without asking, go to **Settings > Updates**.

After a **DIM Hub** update, restart 3ds Max to finish. Tool updates work right away.

---

## Uninstall

In the Manager open **Settings** (gear icon) **> Uninstall > Uninstall DIM Hub**, then restart
3ds Max.

This removes DIM Hub, its toolbar, its startup entry and the tools it installed. Your `.max` scenes
are never changed, and each tool's saved settings are kept, so reinstalling picks up where you
left off.

To remove a single tool, click **⋯** on its card **> Uninstall**.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| The Manager or toolbar doesn't appear after installing | Restart 3ds Max. If it still doesn't appear, drag the `.mzp` in again: reinstalling is safe. |
| The footer shows **Offline** | DIM Hub can't reach GitHub. Check your internet or proxy. Tools you already installed keep working offline. |
| A tool won't start | Open the MAXScript Listener (**F11**) and copy the red error message. |
| Anything else | In **Settings > Developer**, click **Open logs folder** and send `dimhub.log`, along with **Settings > About > Copy Runtime info**. |

Files are installed under `%LOCALAPPDATA%\Autodesk\3dsMax\<version> - 64bit\ENU\scripts\DIM_Hub\`.

---

## For the DIM tools team (publishing)

### Release changes to the team

1. Edit any tool in `dim_tools/<Tool>/SourceCode/<Tool>.py`, or add a new tool folder
   `dim_tools/<NewTool>/SourceCode/<NewTool>.py`.
2. From this repo, run:

   ```powershell
   .\publish.ps1 -Notes "what changed"
   ```

The build compares every tool (code, manuals, icon) with the last build
(`packaging/published.json`):

- **Changed tools** get a patch version bump, and your note becomes their changelog entry.
- **New tool folders** are added to `packaging/tools.json`. Set their category and description
  there, then publish again.
- **Changes to DIM Hub itself** bump the runtime version.

Everything is uploaded to the single rolling GitHub release `catalog`: `catalog.json`, the
tool packages, icons, the runtime package and the installer. Files that are no longer needed
are removed from it. Use `.\publish.ps1 -DryRun` to preview what would be uploaded.

### Test without publishing

`python packaging/build.py` also writes `dist/catalog.local.json`. In the Manager, use
**Settings > Developer > Use a local catalog...** and pick that file.
`python dev/preview.py` renders every screen to `dev/screens/` without 3ds Max.

### Repository layout

```
runtime/dimhub/        the runtime that runs inside 3ds Max (Python + PySide6)
  hub.py               service: catalog, registry, install/run, background jobs
  installer.py         download, sha256 check, extract, swap, runtime self-update
  macros.py            generated macroScripts, category "DIM Hub"
  toolbar.py           docked toolbar in the 3ds Max main window
  ui/                  Manager, cards, Settings, Details, Toolbar Configurator, notification, themes
installer/             files inside DIM_Hub_Installer.mzp
packaging/tools.json   published tools: versions, categories, descriptions, changelogs
packaging/build.py     builds dist/ (packages, icons, catalog.json, runtime zip, .mzp)
packaging/publish.py   uploads dist/ to the "catalog" GitHub release
publish.ps1            build + publish in one step
dev/preview.py         renders every screen without 3ds Max
```

### Listener commands

```python
import dimhub
dimhub.open_manager()                  # or open_manager(tab="discover"), open_manager(settings_page="toolbar")
dimhub.install("viewport capture")     # by name or id
dimhub.run("viewport_capture")
dimhub.check_updates()
```
