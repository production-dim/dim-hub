-- DIM Hub installer (dim.studio)
-- Run by mzp.run after 3ds Max extracts the package to a temp folder.
-- The real work is in install_hub.py next to this file.
(
    local here = getFilenamePath (getSourceFileName())
    local py = substituteString (here + "install_hub.py") "\\" "/"
    try
    (
        python.Execute ("import runpy\nrunpy.run_path(r'" + py + "', run_name='__dimhub_install__')")
    )
    catch
    (
        messageBox ("DIM Hub could not be installed.\n\n" + getCurrentException()) title:"DIM Hub"
    )
)
