# DIM Hub

Package manager for the DIM Studio 3ds Max tools: Discover / Installed / Updates,
one-click install and update from GitHub, a docked toolbar, and settings, all in DIM orange.

## Layout

```
runtime/dimhub/        the runtime that runs inside 3ds Max (Python + PySide6)
  hub.py               service: catalog, registry, install/run, async jobs
  installer.py         download, sha256 check, extract, swap, runtime self-update
  macros.py            generated macroScripts, category "DIM Hub"
  toolbar.py           docked toolbar in the Max main window
  ui/                  Manager, cards, Settings, Details, Toolbar Configurator, themes, icons
installer/             files inside DIM_Hub_Installer.mzp (drag into a viewport)
packaging/tools.json   which tools are published, their versions, categories, changelogs
packaging/build.py     builds dist/ (package zips, icons, catalog.json, runtime zip, .mzp)
packaging/publish.py   uploads dist/ to the rolling "catalog" GitHub release
dev/preview.py         renders every screen to dev/screens/*.png without 3ds Max
```

## Release changes to the team

1. Edit any tool in `dim_tools/<Tool>/SourceCode/<Tool>.py`, or add a new tool folder
   `dim_tools/<NewTool>/SourceCode/<NewTool>.py`.
2. Run `.\publish.ps1 -Notes "what changed"`.

The build compares every tool (code, manuals, icon) with the last build (`packaging/published.json`):
changed tools get a patch version bump and a changelog entry, new folders are added to
`tools.json` (set their category and description there), and changes to DIM Hub itself bump
the runtime version.

On every workstation DIM Hub checks when 3ds Max starts and every hour while it is open.
When something is pending it shows a notification (updated tools, new tools, DIM Hub update)
with **Update all / Open DIM Hub / Later**, and the toolbar button shows the count.
Nothing installs without the user's click unless they turn on
*Settings > Updates > Install tool updates without asking*.

## On a workstation

- Install: drag `DIM_Hub_Installer.mzp` into a 3ds Max viewport.
- Installed under `<user scripts>/DIM_Hub/`, plus `scripts/startup/dimhub_startup.ms`
  and `DIMHub_*.mcr` macros in usermacros.
- Tool settings (`*_settings.json` in usermacros) are kept across updates and uninstall.
- Listener: `import dimhub; dimhub.open_manager()`, `dimhub.install("viewport capture")`.

## Test without publishing

`python packaging/build.py` also writes `dist/catalog.local.json`. In the Manager, use
**Settings > Developer > Use a local catalog...** and pick that file.
