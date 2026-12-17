-- DIM Hub runtime loader (dim.studio). Installed by DIM Hub; removed by Settings > Uninstall.
(
    local runtimeDir = substituteString ((getDir #userScripts) + "\\DIM_Hub\\runtime") "\\" "/"
    if doesDirectoryExist runtimeDir do
    (
        try
        (
            python.Execute ("import sys\nr = r'" + runtimeDir + "'\nif r not in sys.path: sys.path.insert(0, r)\nimport dimhub\ndimhub.startup()")
        )
        catch
        (
            format "DIM Hub: startup failed: %\n" (getCurrentException())
        )
    )
)
