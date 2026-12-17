-- DIM Hub in-Max test, session banner (see hubtest.py). Answers tool installer dialogs with their default button.
(
    local here = getFilenamePath (getSourceFileName())
    global dimTestDialogLog = here + "out\\dialogs.txt"
    makeDir (here + "out") all:true
    fn dimTestDialog =
    (
        local h = DialogMonitorOPS.GetWindowHandle()
        if h != undefined and h != 0 do
        (
            local title = UIAccessor.GetWindowText h
            if title == undefined do title = ""
            local texts = ""
            for c in (windows.getChildrenHWND h) where c[5] != "" and c[5] != undefined do texts += c[5] + " | "
            -- Only the tool installers' own dialogs (titles start with "DIM") are answered.
            local answer = matchPattern title pattern:"DIM*"
            local f = openFile dimTestDialogLog mode:"a"
            if f == undefined do f = createFile dimTestDialogLog
            format "session banner: [%] % %\n" title texts (if answer then "-> default button" else "-> left alone") to:f
            close f
            if answer do UIAccessor.PressDefaultButton()
        )
        true
    )
    DialogMonitorOPS.unRegisterNotification id:#dimHubTest
    DialogMonitorOPS.RegisterNotification dimTestDialog id:#dimHubTest
    DialogMonitorOPS.Enabled = true
    python.ExecuteFile (here + "session_banner.py")
)
