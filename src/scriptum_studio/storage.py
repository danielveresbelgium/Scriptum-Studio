from .brand import APP_ID

"""Locate an independent Churro Python environment without executing candidates."""

import os
from pathlib import Path

from PySide6.QtCore import QDir, QSettings

ROOT = Path(
    os.getenv("SCRIPTUM_STUDIO_HOME") or Path(os.environ["LOCALAPPDATA"]) / APP_ID
)
# Copy preferences once. Never modify old projects, recovery files or credentials.
if not os.getenv("SCRIPTUM_STUDIO_HOME") and not ROOT.exists():
    import tempfile
    legacy = ROOT.with_name("ChurroDocumentStudio.Portable") / "settings.ini"
    ROOT.mkdir(parents=True, exist_ok=True)
    if legacy.is_file() and not legacy.is_symlink():
        try:
            with tempfile.TemporaryDirectory(dir=ROOT) as folder:
                path = Path(folder) / "settings.ini"
                old = QSettings(str(legacy), QSettings.IniFormat)
                new = QSettings(str(path), QSettings.IniFormat)
                for key in old.allKeys():
                    if not any(k in key.lower() for k in ("secret", "password", "token", "apikey", "api_key", "credential")):
                        new.setValue(key, old.value(key))
                new.sync()
                if old.status() == new.status() == QSettings.NoError and path.exists():
                    path.rename(ROOT / "settings.ini")
        except OSError:
            pass
ROOT.mkdir(parents=True, exist_ok=True)
PREF = QSettings(str(ROOT / "settings.ini"), QSettings.IniFormat)


def protected(dest):
    return any(
        Path(p).resolve() in dest.parents
        for k in ("model", "cache")
        if (p := PREF.value("backend/" + k, ""))
    )
