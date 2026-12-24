"""The four tool categories: Hub filter buttons, one 3ds Max toolbar each, and the color
their icons are drawn in. The toolbars are built by shared/DIM_Tools_Toolbar.py (BARS)."""

CATEGORIES = ("Utilities", "Modeling", "Camera", "Materials")
COLORS = {"Utilities": "#f2a93c", "Modeling": "#4bc3c2", "Camera": "#de3030", "Materials": "#2dc75c"}
BAR_NAMES = {   # objectName of each toolbar
    "Utilities": "DIMToolsToolbar_Utilities", "Modeling": "DIMToolsToolbar_Modeling",
    "Camera": "DIMToolsToolbar_Camera", "Materials": "DIMToolsToolbar",
}
# Names used before 1.2.0: tools that left the catalog but are still installed carry them.
_OLD = {"Organization": "Utilities", "Capture": "Camera", "Render": "Materials"}


def current(name):
    return _OLD.get(name, name) or "Other"
