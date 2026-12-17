"""User settings stored as data/settings.json (sectioned, merged over defaults)."""

import copy
import json
import os

from . import paths
from .version import DEFAULT_CATALOG_URL

DEFAULTS = {
    "General": {
        "AutoStart": True,
        "OpenManagerOnStartup": False,
        "FullCards": False,
    },
    "Manager": {
        "LastTab": "installed",
        "Sort": "toolbar",
        "Width": 1120,
        "Height": 810,
    },
    "Updates": {
        "AutoCheckPackages": True,
        "AutoInstallPackages": False,    # off: people are notified and choose when to update
        "AutoCheckRuntime": True,
        "Notifications": True,
        "FrequencyHours": 1,             # also checked at every 3ds Max start
        "KnownPackages": [],             # catalog ids already announced here; others show as "New"
        "LastNotified": "",              # signature of the last popup, so it is not repeated hourly
        "LastCheckUtc": "",
        "CatalogUrl": DEFAULT_CATALOG_URL,
    },
    "Toolbar": {
        "Visible": True,
        "ButtonSize": "medium",      # large | medium | small | icon
        "TitleMode": "name",         # name | none
        "SubtitleMode": "version",   # version | author | none
        "DockPosition": "top",       # top | bottom | left | right
        "Position": {},              # where the user left the bar (edge + neighbour toolbars)
        "Order": [],
        "Hidden": [],
        "Theme": "dim-orange",
    },
    "Themes": {
        "Manager": "dim-orange",
    },
    "Developer": {
        "Enabled": False,
        "DebugLogging": False,
    },
}


class Settings(object):
    def __init__(self):
        self.path = os.path.join(paths.data_dir(), "settings.json")
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        if not os.path.isfile(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                stored = json.load(fh)
        except Exception:
            return
        for section, values in stored.items():
            if isinstance(values, dict):
                self.data.setdefault(section, {}).update(values)

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2)
        os.replace(tmp, self.path)

    def get(self, section, key):
        value = self.data.get(section, {}).get(key)
        if value is None:
            value = DEFAULTS.get(section, {}).get(key)
        return value

    def set(self, section, key, value, save=True):
        self.data.setdefault(section, {})[key] = value
        if save:
            self.save()
